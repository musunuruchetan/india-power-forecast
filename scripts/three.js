// The parts of three.js that docs/map3d.js uses. Builds docs/vendor/three.js:
// npm install --no-save three@0.188.0 esbuild
// npx esbuild scripts/three.js --bundle --minify --format=esm --outfile=docs/vendor/three.js
export { AmbientLight, Box2, BufferAttribute, BufferGeometry, CanvasTexture, Color, DirectionalLight, ExtrudeGeometry, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial, MeshLambertMaterial, Path, PerspectiveCamera, Points, PointsMaterial, Raycaster, Scene, Shape, Spherical, Vector2, Vector3, WebGLRenderer } from "three";
export { OrbitControls } from "three/addons/controls/OrbitControls.js";
