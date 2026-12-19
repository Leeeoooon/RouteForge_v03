/* RouteForge 0.3 — native WebGL2 viewer. Local, no third-party dependency.
   Indexed triangles come directly from /api/preview (same geometry as ZIP). */
(function () {
  'use strict';
  class RouteViewer {
    constructor(canvas) {
      this.canvas = canvas;
      this.gl = canvas.getContext('webgl2', { antialias: true, alpha: false });
      if (!this.gl) throw Error('WebGL2 indisponible');
      const gl = this.gl;
      const vs = `#version 300 es
        in vec3 position;
        uniform vec3 center;
        uniform vec4 rotation;
        uniform vec3 scaling;
        out vec3 world;
        void main() {
          vec3 p = position - center;
          float u = p.x * rotation.x - p.y * rotation.y;
          float q = p.x * rotation.y + p.y * rotation.x;
          float v = -q * rotation.w + p.z * rotation.z;
          float depth = -q * rotation.z - p.z * rotation.w;
          gl_Position = vec4(u * scaling.x, v * scaling.y, depth * scaling.z, 1.0);
          world = p;
        }`;
      const fs = `#version 300 es
        precision highp float;
        in vec3 world;
        uniform vec3 color;
        out vec4 pixel;
        void main() {
          vec3 n = normalize(cross(dFdx(world), dFdy(world)));
          if (n.z < 0.0) n = -n;
          float light = 0.58 + 0.42 * max(0.0, dot(n, normalize(vec3(-0.4, 0.6, 1.0))));
          pixel = vec4(color * light, 1.0);
        }`;
      const shaders = [];
      const shader = (type, source) => {
        const sh = gl.createShader(type); shaders.push(sh);
        gl.shaderSource(sh, source); gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(sh));
        return sh;
      };
      const program = gl.createProgram();
      try {
        gl.attachShader(program, shader(gl.VERTEX_SHADER, vs));
        gl.attachShader(program, shader(gl.FRAGMENT_SHADER, fs));
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
      } finally { shaders.forEach(sh => gl.deleteShader(sh)); }
      this.program = program;
      this.position = gl.getAttribLocation(program, 'position');
      this.uniforms = Object.fromEntries(['center','rotation','scaling','color'].map(k => [k, gl.getUniformLocation(program,k)]));
      this.parts = []; this.scene = null; this.lost = false;
      canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.lost = true; window.dispatchEvent(new Event('routeforge-viewer-lost')); });
    }
    clear() {
      const gl = this.gl;
      for (const p of this.parts) { gl.deleteVertexArray(p.vao); gl.deleteBuffer(p.vbo); gl.deleteBuffer(p.ebo); }
      this.parts = []; this.scene = null;
    }
    upload(scene) {
      if (this.lost || this.gl.isContextLost()) throw Error('Contexte WebGL perdu');
      if (scene === this.scene) return;
      this.clear();
      const gl = this.gl, lo = [Infinity,Infinity,Infinity], hi = [-Infinity,-Infinity,-Infinity];
      for (const m of scene.meshes) {
        const v = new Float32Array(m.vertices.length * 3);
        for (let i=0; i<m.vertices.length; i++) for (let k=0;k<3;k++) {
          const x=m.vertices[i][k]; v[3*i+k]=x; lo[k]=Math.min(lo[k],x); hi[k]=Math.max(hi[k],x);
        }
        const indices = new Uint32Array(m.faces.length * 3);
        for (let i=0;i<m.faces.length;i++) indices.set(m.faces[i],3*i);
        const vao=gl.createVertexArray(), vbo=gl.createBuffer(), ebo=gl.createBuffer();
        this.parts.push({vao,vbo,ebo,count:indices.length,color:m.material==='asphalt'?[.55,.59,.63]:m.name.includes('TERRAIN')?[.30,.46,.32]:[.40,.53,.35]});
        gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER,vbo); gl.bufferData(gl.ARRAY_BUFFER,v,gl.STATIC_DRAW);
        gl.enableVertexAttribArray(this.position); gl.vertexAttribPointer(this.position,3,gl.FLOAT,false,0,0);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ebo); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW);
      }
      gl.bindVertexArray(null);
      if (gl.getError() !== gl.NO_ERROR) { this.clear(); throw Error('Allocation GPU impossible'); }
      this.center=lo.map((x,k)=>(x+hi[k])/2);
      this.diameter=Math.max(40,Math.hypot(...hi.map((x,k)=>x-lo[k])));
      this.scene=scene;
    }
    draw(yaw,tilt,zoom) {
      if (!this.scene || this.lost || this.gl.isContextLost()) throw Error('Scène WebGL indisponible');
      const gl=this.gl, c=this.canvas, r=c.getBoundingClientRect(), dpr=Math.min(window.devicePixelRatio||1,2);
      const w=Math.max(1,Math.round(r.width*dpr)), h=Math.max(1,Math.round(r.height*dpr));
      if(c.width!==w)c.width=w;if(c.height!==h)c.height=h;
      gl.viewport(0,0,w,h); gl.clearColor(.067,.098,.133,1); gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);gl.useProgram(this.program);
      const s=1.64*Math.min(w,h)*zoom/this.diameter;
      gl.uniform3fv(this.uniforms.center,this.center);
      gl.uniform4f(this.uniforms.rotation,Math.cos(yaw),Math.sin(yaw),Math.cos(tilt),Math.sin(tilt));
      gl.uniform3f(this.uniforms.scaling,s/w,s/h,1.8/this.diameter);
      for(const p of this.parts) { gl.uniform3fv(this.uniforms.color,p.color);gl.bindVertexArray(p.vao);gl.drawElements(gl.TRIANGLES,p.count,gl.UNSIGNED_INT,0); }
      gl.bindVertexArray(null);
    }
  }
  window.RouteViewer = RouteViewer;
})();
