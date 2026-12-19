/* Offline UI regression tests, no browser or network required. Run node dev/test_ui_consistency.js. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const js = html.match(/<script>([\s\S]*)<\/script>/)[1];

async function main() {
    const elements = new Map(), downloads = [], requests = [];
    const ctx = new Proxy({}, {get:(o,k)=>o[k]||(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
    const defaults = {width:'6',step:'10',name:'demo',shoulder:'8',crown:'2',
                      bank:'0',smooth:'0',terrain_width:'50',terrain_step:'10'};
    function el(id) {
        if (!elements.has(id)) elements.set(id,{
            value:defaults[id]??'',checked:false,style:{},files:[],
            getBoundingClientRect:()=>({width:800,height:300}),
            getContext:()=>ctx,addEventListener(){}
        });
        return elements.get(id);
    }
    const document = {getElementById:el,createElement:()=>({click(){downloads.push(this.download)}})};
    const fetch = (url,options)=>new Promise(resolve=>requests.push({url,options,resolve}));
    const state = new Function('document','window','location','devicePixelRatio','fetch','URL','setTimeout',
        js+'\nreturn {route:()=>data};')(document,{addEventListener(){}},
        {protocol:'http:'},1,fetch,{createObjectURL:()=>'blob:test',revokeObjectURL(){}},()=>{});
    const route = {points:[[0,0,0],[100,0,1]],altitudes:[800,801],geo:[],length:100,
                   source:'test route',demo:false};
    const reply = (r=route)=>({ok:true,json:async()=>r,blob:async()=>({})});

    el('carroz').onclick();
    let pending = el('generate').onclick();
    assert.equal(requests.length,1);
    el('demo').onclick();
    requests.shift().resolve(reply());
    await pending;
    assert.equal(state.route().demo,true,'stale build overrode demo');

    el('carroz').onclick();
    el('raster').value='old.tif'; el('ortho').checked=true;
    pending=el('generate').onclick();
    requests.shift().resolve(reply()); await pending;
    assert.equal(state.route().demo,false);
    assert.equal(el('raster').value,'');
    assert.equal(el('ortho').checked,false);

    el('raster').value='old.tif'; el('ortho').checked=true;
    const gpx={name:'track.gpx',size:20,text:async()=>'<gpx/>'};
    el('importfile').files=[gpx];
    pending=el('importfile').onchange({target:el('importfile')});
    await Promise.resolve();
    assert.equal(requests.length,1);
    requests.shift().resolve(reply()); await pending;
    assert.equal(el('raster').value,'');
    assert.equal(el('ortho').checked,false);

    let release;
    const slow={name:'track.json',size:20,text:()=>new Promise(resolve=>release=resolve)};
    el('importfile').files=[slow];
    pending=el('importfile').onchange({target:el('importfile')});
    el('demo').onclick(); release(JSON.stringify({route})); await pending;
    assert.equal(state.route().demo,true,'stale file import overrode demo');

    el('ortho').checked=true; el('ortho').oninput();
    assert.equal(el('terrain_grid').checked,true);
    el('terrain_grid').checked=false; el('terrain_grid').oninput();
    assert.equal(el('ortho').checked,false);

    el('name').value='old'; pending=el('bundle').onclick();
    el('name').value='new'; requests.shift().resolve(reply()); await pending;
    assert.equal(downloads[0],'old.zip');

    const profile=js.split(/\r?\n/).find(x=>x.startsWith('function profile()'));
    const plot=[];
    const c={beginPath(){},moveTo(x,y){plot.push(x)},lineTo(x,y){plot.push(x)},stroke(){},fillText(){}};
    new Function('canvas','data',profile+';profile()')(()=>[c,144,100],
        {points:[[0,0,0],[1,0,1],[100,0,2]],altitudes:[800,801,802],length:100});
    assert.deepEqual(plot.slice(-3),[32,33,132]);
    console.log('7 UI checks passed (mock DOM, not browser/WebGL).');
}
main().catch(e=>{console.error(e);process.exitCode=1});
