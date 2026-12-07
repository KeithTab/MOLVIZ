import { useEffect, useRef, useState } from "react";
import {
  BufferGeometry,
  BufferAttribute,
  Mesh,
  MeshPhongMaterial,
  Scene,
  PerspectiveCamera,
  WebGLRenderer,
  DirectionalLight,
  HemisphereLight,
  Color,
  DoubleSide,
  Vector3,
  Quaternion,
} from "three";
import { Rotate3D, Hand, ZoomIn, ZoomOut, Scan } from "lucide-react";
const V = (x = 0, y = 0, z = 0) => new Vector3(x, y, z);
const decode = (str, Type) =>
  new Type(Uint8Array.from(atob(str), (c) => c.charCodeAt(0)).buffer);
const tintBlue = new Color("#554ad5"),
  tintGreen = new Color("#039ca5"),
  tintLig = new Color("#dc8238");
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
function moleculeGeometry(data) {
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
    if (rgb[i] === 80 && rgb[i + 1] === 197)
      col
        .copy(tintBlue)
        .lerp(
          tintGreen,
          clamp((p[i] + 0.45 * p[i + 2] - lo) / (hi - lo || 1), 0, 1),
        );
    else if (rgb[i] === 233 && rgb[i + 1] === 180) col.copy(tintLig);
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
function paintMesh(ctx, geo, camera, w, h) {
  const pos = geo.attributes.position.array,
    norm = geo.attributes.normal.array,
    col = geo.attributes.color.array,
    idx = geo.index.array;
  const projected = new Float32Array(pos.length),
    light = V(-0.45, 0.65, 1).normalize().applyQuaternion(camera.quaternion);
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
  ctx.clearRect(0, 0, w, h);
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
    const frame = mount.current,
      scene = new Scene(),
      g = moleculeGeometry(model.mesh);
    const surface = new MeshPhongMaterial({
      vertexColors: true,
      side: DoubleSide,
      shininess: 42,
      specular: 0x486175,
    });
    scene.add(new Mesh(g, surface));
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
    scene.add(new HemisphereLight(0xf5fcff, 0xb1b8cd, 1.85));
    const key = new DirectionalLight(0xffffff, 2.2);
    key.position.set(-3, 4, 5);
    camera.add(key);
    const fill = new DirectionalLight(0xb9e7fc, 1.05);
    fill.position.set(3, 2, -2);
    camera.add(fill);
    scene.add(camera);
    let renderer,
      ctx,
      canvas = document.createElement("canvas");
    try {
      renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true });
      renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    } catch {
      canvas = document.createElement("canvas");
      ctx = canvas.getContext("2d");
    }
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
      if (renderer) renderer.render(scene, camera);
      else paintMesh(ctx, g, camera, w, h);
      const distance = poseRef.current.view.distance,
        perPixel = (36 * distance) / (lens * w);
      const power = 10 ** Math.floor(Math.log10(perPixel * 60));
      const units =
        ([5, 2, 1].find((v) => v * power <= perPixel * 70) || 1) * power;
      setScale({
        width: units / perPixel,
        label: Number(units.toPrecision(2)) + " Å",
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
      if (renderer) renderer.setSize(w, h, false);
      else {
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
    resize();
    return () => {
      disposed = true;
      observer.disconnect();
      cancelAnimationFrame(raf);
      Object.entries(events).forEach(([k, v]) =>
        canvas.removeEventListener(k, v),
      );
      g.dispose();
      surface.dispose();
      renderer?.dispose();
      canvas.remove();
      actions.current = null;
    };
  }, [model, cameraSpec, aspect, poseRef, dirtyRef]);
  return (
    <div className="viewport-stage">
      <div
        className="frame-box"
        style={{ aspectRatio: aspect }}
        ref={mount}
      ></div>
      <div className="stage-hud">
        <span className="hud-dot" />
        Perspective
      </div>
      <canvas className="axis" ref={axis} width="70" height="58" />
      {scale && (
        <div className="ruler" style={{ width: scale.width }}>
          <span>{scale.label}</span>
        </div>
      )}
      <div className="view-tools">
        {[
          [Rotate3D, "Orbit", "orbit"],
          [Hand, "Pan", "pan"],
          [ZoomIn, "Zoom in", 1],
          [ZoomOut, "Zoom out", -1],
          [Scan, "Fit structure", 0],
        ].map(([Icon, label, act]) => (
          <button
            type="button"
            key={label}
            title={label}
            aria-label={label}
            className={mode === act ? "chosen" : ""}
            onClick={() =>
              typeof act === "string"
                ? setMode(act)
                : act
                  ? actions.current?.zoom(act)
                  : actions.current?.reset()
            }
          >
            <Icon size={16} />
          </button>
        ))}
      </div>
    </div>
  );
}
