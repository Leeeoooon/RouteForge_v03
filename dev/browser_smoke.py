"""Optional offline browser checks: pip install playwright; playwright install chromium.
Set ROUTEFORGE_CHROMIUM to a system Chromium executable if needed. Port 8765 must be free.
"""
import io,json,os,sys,threading,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import app
from playwright.sync_api import sync_playwright
server=app.ThreadingHTTPServer(('127.0.0.1',8765),app.Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with sync_playwright() as pw:
        opts={'headless':True,'args':['--enable-unsafe-swiftshader','--use-angle=swiftshader']}
        if os.environ.get('ROUTEFORGE_CHROMIUM'):opts['executable_path']=os.environ['ROUTEFORGE_CHROMIUM']
        browser=pw.chromium.launch(**opts)
        page=browser.new_page(viewport={'width':1500,'height':1000},accept_downloads=True)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/*',lambda route:route.continue_() if route.request.url.startswith('http://127.0.0.1:8765/') else route.abort())
        page.goto('http://127.0.0.1:8765/')
        page.locator('#quality').click();page.wait_for_function("document.querySelector('#renderinfo').textContent.startsWith('WebGL2')")
        assert page.evaluate('exact.stats.triangles')==1440
        page.locator('#importfile').set_input_files(str(ROOT/'examples/demo_terrain.json'))
        page.wait_for_function("document.querySelector('#raster').value==='demo_terrain.tif'")
        page.locator('#quality').click();page.wait_for_function("document.querySelector('#renderinfo').textContent.includes('terrain raster')")
        assert page.evaluate('exact.meshes.length')==5
        assert page.evaluate('exact.stats.triangles')==4320
        # Verify actual rendered pixels, not just a successful WebGL context.
        painted=page.evaluate('''() => {viewer.draw(yaw,tilt,zoom);const gl=viewer.gl,c=viewer.canvas,b=new Uint8Array(c.width*c.height*4);gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,b);let n=0;for(let i=0;i<b.length;i+=4)if(b[i+1]>45)n++;return n;}''')
        assert painted>100, painted
        page.locator('#previewGL').scroll_into_view_if_needed();before=page.evaluate('yaw');box=page.locator('#previewGL').bounding_box();page.mouse.move(box['x']+box['width']/2,box['y']+100);page.mouse.down();page.mouse.move(box['x']+box['width']/2+60,box['y']+140);page.mouse.up();assert page.evaluate('yaw')!=before
        page.locator('#resetview').click();assert page.evaluate('yaw')==-.65
        with page.expect_download() as dl:page.locator('#bundle').click()
        with zipfile.ZipFile(dl.value.path()) as z:
            scene=json.loads(z.read('demo_terrain/scene.json'));assert scene==page.evaluate('exact')
        if os.environ.get('ROUTEFORGE_SCREENSHOT'):page.screenshot(path=os.environ['ROUTEFORGE_SCREENSHOT'],full_page=True)
        page.locator('#raster').fill('absent.tif');assert page.evaluate('exact') is None
        page.locator('#quality').click();page.wait_for_function("document.querySelector('#status').textContent.includes('introuvable')")
        project = os.environ.get('ROUTEFORGE_REAL_PROJECT')
        if project:
            expected=json.loads(Path(project).read_bytes())
            page.locator('#importfile').set_input_files(project)
            page.wait_for_function("document.querySelector('#lidar_mnt').checked")
            page.locator('#terrain').click()
            page.wait_for_function("document.querySelector('#status').textContent.includes('MNT IGN disponible')")
            page.locator('#quality').click()
            page.wait_for_function("document.querySelector('#renderinfo').textContent.includes('terrain raster')")
            with page.expect_download() as downloaded:
                page.locator('#bundle').click()
            with zipfile.ZipFile(downloaded.value.path()) as z:
                scene=json.loads(z.read(expected['name']+'/scene.json'))
                assert scene==page.evaluate('exact')
                print(f"Projet réel : {scene['stats']['triangles']} triangles, parité WebGL/ZIP.")
        assert not errors,errors
        browser.close()
        # Browser with WebGL disabled exercises the actual Canvas fallback.
        opts['args']=['--disable-webgl'];browser=pw.chromium.launch(**opts)
        page=browser.new_page();page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1:8765/') else r.abort())
        page.goto('http://127.0.0.1:8765/');page.locator('#quality').click();page.wait_for_function("document.querySelector('#renderinfo').textContent==='Canvas · maillage exact'")
        browser.close()
        print(f'PASS: WebGL2 rendered {painted} non-background pixels, orbit/reset, GeoTIFF, export matches preview, invalid raster, Canvas fallback.')
finally:server.shutdown();server.server_close();thread.join()
