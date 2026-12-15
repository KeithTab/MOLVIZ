import { useEffect, useRef, useState } from "react";
import {
  BufferGeometry,
  BufferAttribute,
  Mesh,
  MeshPhongMaterial,
  Scene,
  PerspectiveCamera,
  WebGLRenderer,
  PCFShadowMap,
  DirectionalLight,
  HemisphereLight,
  Color,
  DoubleSide,
  Vector3,
  Quaternion,
} from "three";
import { Popover } from "@radix-ui/themes";
import { Rotate3D, Hand, Plus, Minus, Scan, CircleHelp } from "lucide-react";
const V = (x = 0, y = 0, z = 0) => new Vector3(x, y, z);
const decode = (str, Type) =>
  new Type(Uint8Array.from(atob(str), (c) => c.charCodeAt(0)).buffer);
const tintViolet = new Color("#7048d8"),
  tintBlue = new Color("#375fe2"),
  tintCyan = new Color("#05a7c9"),
  tintLig = new Color("#f49332");
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
function ball(x, y) {
  const r = x * x + y * y;
  return V(x, y, r < 0.5 ? Math.sqrt(1 - r) : 0.5 / Math.sqrt(r)).normalize();
}
function restore(camera, spec) {
  const target = V(...spec.view.target),
    back = V(...spec.direction).normalize();
  camera.up.set(...spec.view.up);
  camera.position.copy(target).addScaledVector(back, spec.view.distance);
  camera.lookAt(target);
  return target;
}
function projection(camera, p, w, h) {
  const n = p.clone().project(camera);
  return [((n.x + 1) * w) / 2, ((1 - n.y) * h) / 2, n.z];
}
// A bounded shadow map makes crossings in the opaque ribbon guide easier to read.
function lightGuide(renderer, scene, key, mesh) {
  const direction = key.position.clone().normalize();
  mesh.geometry.computeBoundingSphere();
  const { center, radius } = mesh.geometry.boundingSphere;
  key.target.position.copy(center);
  scene.add(key, key.target);
  Object.assign(key.shadow.camera, {
    left: -radius, right: radius, bottom: -radius, top: radius,
    near: .01, far: 4 * radius,
  });
  key.shadow.camera.updateProjectionMatrix();
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.intensity = .38;
  key.shadow.radius = 3;
  key.shadow.bias = -.0004;
  key.shadow.normalBias = radius * .004;
  key.castShadow = mesh.receiveShadow = mesh.castShadow = true;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  return (camera) => key.position.copy(direction).applyQuaternion(camera.quaternion)
    .multiplyScalar(radius * 2).add(center);
}
function moleculeGeometry(data, styled) {
  const p = decode(data.vertices, Float32Array),
    n = decode(data.normals, Float32Array),
    rgb = decode(data.colors, Uint8Array);
  const index = decode(data.indices, Uint32Array),
    colors = new Float32Array(p.length);
  let lo = Infinity,
    hi = -Infinity;
  for (let i = 0; i < p.length; i += 3) {
    const g = p[i] + 0.45 * p[i + 2];
    lo = Math.min(lo, g);
    hi = Math.max(hi, g);
  }
  const col = new Color();
  for (let i = 0; i < p.length; i += 3) {
    if (!styled && rgb[i] === 80 && rgb[i + 1] === 197) {
      const t = clamp((p[i] + 0.45 * p[i + 2] - lo) / (hi - lo || 1), 0, 1);
      if (t < 0.5) col.copy(tintViolet).lerp(tintBlue, t * 2);
      else col.copy(tintBlue).lerp(tintCyan, (t - 0.5) * 2);
    } else if (!styled && rgb[i] === 233 && rgb[i + 1] === 180) col.copy(tintLig);
    else col.setRGB(rgb[i] / 255, rgb[i + 1] / 255, rgb[i + 2] / 255, "srgb");
    col.toArray(colors, i);
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(p, 3));
  geometry.setAttribute("normal", new BufferAttribute(n, 3));
  geometry.setAttribute("color", new BufferAttribute(colors, 3));
  geometry.setIndex(new BufferAttribute(index, 1));
  return geometry;
}
// Painter's algorithm also keeps the shaded molecular guide interactive on software-only WebKit.
function paintMesh(ctx, geo, camera, w, h, keyPosition) {
  const pos = geo.attributes.position.array,
    norm = geo.attributes.normal.array,
    col = geo.attributes.color.array,
    idx = geo.index.array;
  const projected = new Float32Array(pos.length),
    light = keyPosition.clone().normalize().applyQuaternion(camera.quaternion);
  const temp = V(),
    shades = new Array(pos.length / 3);
  for (let i = 0; i < pos.length; i += 3) {
    const [x, y, z] = projection(camera, temp.fromArray(pos, i), w, h);
    projected.set([x, y, z], i);
    const amount = 0.64 + 0.52 * Math.abs(light.dot(temp.fromArray(norm, i)));
    shades[i / 3] =
      "rgb(" +
      [0, 1, 2]
        .map((j) =>
          Math.round(
            255 * Math.pow(clamp(col[i + j] * amount + 0.012, 0, 1), 1 / 2.2),
          ),
        )
        .join(",") +
      ")";
  }
  const faces = [];
  for (let i = 0; i < idx.length; i += 3) {
    const a = idx[i] * 3,
      b = idx[i + 1] * 3,
      c = idx[i + 2] * 3;
    faces.push([
      projected[a + 2] + projected[b + 2] + projected[c + 2],
      a,
      b,
      c,
    ]);
  }
  faces.sort((a, b) => b[0] - a[0]);
  ctx.lineWidth = 0.55;
  for (const [, a, b, c] of faces) {
    ctx.fillStyle = ctx.strokeStyle = shades[a / 3];
    ctx.beginPath();
    ctx.moveTo(projected[a], projected[a + 1]);
    ctx.lineTo(projected[b], projected[b + 1]);
    ctx.lineTo(projected[c], projected[c + 1]);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }
}
export default function Viewport({
  model,
  cameraSpec,
  aspect,
  poseRef,
  dirtyRef,
  onEdit,
  onFocus,
  mode,
  setMode,
}) {
  const mount = useRef(null),
    axis = useRef(null),
    actions = useRef(null),
    callbacks = useRef({}),
    [scale, setScale] = useState("");
  callbacks.current = { onEdit, onFocus, mode };
  useEffect(() => {
    if (!model?.mesh || !mount.current) return;
    const frame = mount.current, scene = new Scene();
    const meshes = [model.mesh, ...(model.overlays || [])].map((batch) => {
      const opacity = batch.opacity ?? 1;
      const material = new MeshPhongMaterial({
        vertexColors: true, side: DoubleSide,
        shininess: model.style ? 4 + 94 * (1 - batch.roughness) : 28,
        specular: model.style ? 0x486175 : 0x394578, opacity, transparent: opacity < 1, depthWrite: opacity >= 1,
      });
      const mesh = new Mesh(moleculeGeometry(batch, !!model.style), material);
      scene.add(mesh);
      return mesh;
    });
    const start =
      dirtyRef.current && poseRef.current ? poseRef.current : cameraSpec;
    let lens = start.lens;
    const camera = new PerspectiveCamera(
      (2 * Math.atan(18 / (lens * aspect)) * 180) / Math.PI,
      aspect,
      0.01,
      1e7,
    );
    let target = restore(camera, start),
      initial = cameraSpec.view.distance;
    // Keep the key and rim lights in view space when the camera orbits or pans.
    scene.add(new HemisphereLight(0xfbfcff, 0xafaed6, 1.48));
    const key = new DirectionalLight(model.style?.tint || 0xffffff, 2.35);
    key.position.set(-3, 4, 5);
    if (model.style)
      key.position.applyAxisAngle(V(0, 0, 1), model.style.angle * Math.PI / 180);
    camera.add(key, key.target);
    const fill = new DirectionalLight(0xc0e3ff, 1.48);
    fill.position.set(3, 2, -2);
    camera.add(fill, fill.target);
    scene.add(camera);
    const small = meshes[0].geometry.attributes.position.count < 100000;
    let updateKey, renderer,
      ctx,
      canvas = document.createElement("canvas");
    try {
      renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true });
    } catch {
      canvas = document.createElement("canvas");
      ctx = canvas.getContext("2d");
    }
    if (renderer && small && !model.style)
      updateKey = lightGuide(renderer, scene, key, meshes[0]);
    canvas.setAttribute("aria-label", "Interactive molecular structure");
    frame.appendChild(canvas);
    let w = 1,
      h = 1,
      last = null,
      raf = 0,
      disposed = false;
    const record = () => {
      camera.updateMatrixWorld();
      const d = camera.position.distanceTo(target);
      poseRef.current = {
        lens,
        direction: camera.position.clone().sub(target).normalize().toArray(),
        view: {
          target: target.toArray(),
          up: V(0, 1, 0).applyQuaternion(camera.quaternion).toArray(),
          distance: d,
        },
      };
    };
    const draw = () => {
      raf = 0;
      if (disposed) return;
      record();
      if (renderer) {
        updateKey?.(camera);
        renderer.render(scene, camera);
      } else {
        ctx.clearRect(0, 0, w, h);
        for (const mesh of meshes) {
          ctx.globalAlpha = mesh.material.opacity;
          paintMesh(ctx, mesh.geometry, camera, w, h, key.position);
        }
        ctx.globalAlpha = 1;
      }
      const distance = poseRef.current.view.distance,
        perPixel = (36 * distance) / (lens * w);
      const power = 10 ** Math.floor(Math.log10(perPixel * 60));
      const units =
        ([5, 2, 1].find((v) => v * power <= perPixel * 70) || 1) * power;
      setScale({
        width: units / perPixel,
        label: Number(units.toPrecision(2)) + " Å",
        zoom: Math.round(100 * (lens / model.camera.lens) * model.camera.view.distance / distance),
      });
      const a = axis.current?.getContext("2d");
      if (a) {
        a.clearRect(0, 0, 70, 58);
        a.font = "bold 9px monospace";
        a.lineWidth = 1.7;
        const inv = camera.quaternion.clone().invert();
        [
          [V(1, 0, 0), "#b5735b", "X"],
          [V(0, 1, 0), "#398e81", "Y"],
          [V(0, 0, 1), "#7770af", "Z"],
        ].forEach(([dir, c, s]) => {
          dir.applyQuaternion(inv);
          const x = 31 + dir.x * 20,
            y = 31 - dir.y * 20;
          a.strokeStyle = a.fillStyle = c;
          a.beginPath();
          a.moveTo(31, 31);
          a.lineTo(x, y);
          a.stroke();
          a.fillText(s, x + dir.x * 5 - 2, y - dir.y * 5 + 3);
        });
      }
    };
    const redraw = () => {
      record();
      if (!raf) raf = requestAnimationFrame(draw);
    };
    const resize = () => {
      w = frame.clientWidth;
      h = frame.clientHeight;
      if (!w || !h) return;
      if (renderer) {
        const ratio = Math.min(Math.max(devicePixelRatio, small ? 1.6 : 1), 2,
          Math.max(1, Math.sqrt(2400000 / (w * h))));
        renderer.setDrawingBufferSize(w, h, ratio);
      } else {
        canvas.width = w;
        canvas.height = h;
      }
      redraw();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(frame);
    const modified = () => {
      callbacks.current.onEdit();
      redraw();
    };
    const zoom = (steps) => {
      const d = clamp(
        camera.position.distanceTo(target) * Math.pow(0.86, steps),
        Math.max(0.02, initial / 100),
        Math.min(1e8, initial * 100),
      );
      camera.position.sub(target).normalize().multiplyScalar(d).add(target);
      modified();
    };
    function pointer(e) {
      const box = frame.getBoundingClientRect();
      const size = Math.min(w, h);
      return ball(
        ((e.clientX - box.left - w / 2) * 2) / size,
        ((h / 2 - e.clientY + box.top) * 2) / size,
      );
    }
    function down(e) {
      if (e.button > 2) return;
      canvas.setPointerCapture(e.pointerId);
      last = { x: e.clientX, y: e.clientY, p: pointer(e), button: e.button };
    }
    function move(e) {
      if (!last) return;
      const dx = e.clientX - last.x,
        dy = e.clientY - last.y,
        p = pointer(e),
        d = camera.position.distanceTo(target);
      if (e.shiftKey) {
        const q = new Quaternion().setFromAxisAngle(V(0, 0, 1), dx * 0.012);
        camera.quaternion.multiply(q);
      } else if (last.button !== 0 || callbacks.current.mode === "pan") {
        const delta = V(-dx, dy, 0)
          .applyQuaternion(camera.quaternion)
          .multiplyScalar((36 * d) / (lens * w));
        target.add(delta);
        camera.position.add(delta);
      } else {
        camera.quaternion.multiply(
          new Quaternion().setFromUnitVectors(p, last.p),
        );
        camera.position.copy(
          V(0, 0, d).applyQuaternion(camera.quaternion).add(target),
        );
      }
      camera.up.copy(V(0, 1, 0).applyQuaternion(camera.quaternion));
      last = { x: e.clientX, y: e.clientY, p, button: last.button };
      modified();
    }
    const up = () => {
      last = null;
    };
    const wheel = (e) => {
      e.preventDefault();
      zoom(clamp(-e.deltaY / 100, -3, 3));
    };
    const menu = (e) => e.preventDefault();
    const focus = (e) => {
      const box = frame.getBoundingClientRect(),
        x = e.clientX - box.left,
        y = e.clientY - box.top;
      let best = 22,
        index = -1;
      model.anchors.forEach((v, i) => {
        const [px, py] = projection(camera, V(...v), w, h);
        const d = Math.hypot(px - x, py - y);
        if (d < best) {
          index = i;
          best = d;
        }
      });
      if (index >= 0) {
        const dest = V(...model.anchors[index]);
        camera.position.add(dest.clone().sub(target));
        target = dest;
        callbacks.current.onFocus(model.anchorNames[index]);
        modified();
      }
    };
    const events = {
      pointerdown: down,
      pointermove: move,
      pointerup: up,
      pointercancel: up,
      dblclick: focus,
      contextmenu: menu,
      wheel,
    };
    Object.entries(events).forEach(([k, v]) =>
      canvas.addEventListener(k, v, { passive: false }),
    );
    actions.current = {
      zoom,
      reset: () => {
        lens = model.camera.lens;
        camera.fov = (2 * Math.atan(18 / (lens * aspect)) * 180) / Math.PI;
        camera.updateProjectionMatrix();
        target = restore(camera, model.camera);
        modified();
      },
    };
    function shortcut(event) {
      if (event.metaKey || event.ctrlKey || event.altKey || event.defaultPrevented) return;
      if (event.target.closest?.("input, textarea, select, [contenteditable], [role=listbox]")) return;
      const overlay = document.querySelector('[role=dialog], [role=listbox], [role=menu]');
      if (overlay && !overlay.contains(frame)) return;
      switch (event.key.toLowerCase()) {
        case "o": setMode("orbit"); break;
        case "p": setMode("pan"); break;
        case "+": case "=": zoom(1); break;
        case "-": zoom(-1); break;
        case "0": actions.current.reset(); break;
        default: return;
      }
      event.preventDefault();
    }
    document.addEventListener("keydown", shortcut);
    resize();
    return () => {
      document.removeEventListener("keydown", shortcut);
      disposed = true;
      observer.disconnect();
      cancelAnimationFrame(raf);
      Object.entries(events).forEach(([k, v]) =>
        canvas.removeEventListener(k, v),
      );
      for (const mesh of meshes) {
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      key.shadow.dispose();
      renderer?.dispose();
      renderer?.forceContextLoss();
      canvas.remove();
      actions.current = null;
    };
  }, [model, cameraSpec, aspect, poseRef, dirtyRef, setMode]);
  return (
    <div className="viewport-stage">
      <div
        className={"frame-box" + (aspect < 1.5 ? " narrow-frame" : "")}
        style={{ aspectRatio: aspect, background: model.style ?
          `linear-gradient(${model.style.top}, ${model.style.bottom})` : undefined }}
        ref={mount}
      ></div>
      <canvas className="axis" ref={axis} width="70" height="58" />
      {scale && (
        <div className="ruler" style={{ width: scale.width }}>
          <span>{scale.label}</span>
        </div>
      )}
      <div className="view-tools" role="group" aria-label="View controls">
        <button type="button" title="Orbit (O)" aria-label="Orbit" aria-pressed={mode === "orbit"}
          onClick={() => setMode("orbit")}><Rotate3D size={19} /></button>
        <button type="button" title="Pan (P)" aria-label="Pan" aria-pressed={mode === "pan"}
          onClick={() => setMode("pan")}><Hand size={17} /></button>
        <i />
        <button type="button" title="Zoom out (−)" aria-label="Zoom out"
          onClick={() => actions.current?.zoom(-1)}><Minus size={16} /></button>
        <output aria-label="Zoom">{scale?.zoom || 100}%</output>
        <button type="button" title="Zoom in (+)" aria-label="Zoom in"
          onClick={() => actions.current?.zoom(1)}><Plus size={16} /></button>
        <i />
        <button type="button" title="Fit structure (0)" aria-label="Fit structure"
          onClick={() => actions.current?.reset()}><Scan size={18} /></button>
        <Popover.Root>
          <Popover.Trigger>
            <button type="button" title="View controls" aria-label="View controls"><CircleHelp size={17} /></button>
          </Popover.Trigger>
          <Popover.Content className="tool-help" side="top" sideOffset={12} align="end">
            <h3>View controls</h3>
            <dl>
              <dt>Orbit</dt><dd>Drag · O</dd>
              <dt>Pan</dt><dd>Right drag · P</dd>
              <dt>Roll</dt><dd>Shift + drag</dd>
              <dt>Zoom</dt><dd>Scroll · + / −</dd>
              <dt>Center on atom</dt><dd>Double-click</dd>
              <dt>Fit structure</dt><dd>0</dd>
            </dl>
          </Popover.Content>
        </Popover.Root>
      </div>
    </div>
  );
}
