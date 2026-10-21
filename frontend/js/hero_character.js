import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

(function initPenguinHero() {
  const canvas = document.getElementById('penguin-canvas');
  const loadingIndicator = document.getElementById('penguin-loading');
  const welcomeSection = document.getElementById('view-welcome');
  const wrapper = document.getElementById('penguin-hero-wrapper');

  if (!canvas || !wrapper) {
    console.warn('[Hero Character] Penguin canvas mount point not found.');
    return;
  }

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const scene = new THREE.Scene();
  const renderer = new THREE.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    powerPreference: 'high-performance',
  });

  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.2;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 1000);
  const ambientLight = new THREE.AmbientLight(0xffffff, 1.15);
  const keyLight = new THREE.DirectionalLight(0xfff7ec, 2.6);
  const fillLight = new THREE.DirectionalLight(0xd7e0f2, 0.8);
  const rimLight = new THREE.DirectionalLight(0xb7ff5a, 0.5);
  const hemisphereLight = new THREE.HemisphereLight(0xf4f1e9, 0x20242b, 0.65);
  keyLight.position.set(4, 6, 5);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.camera.near = 0.1;
  keyLight.shadow.camera.far = 20;
  fillLight.position.set(-5, 2, 4);
  rimLight.position.set(0, 4, -5);
  scene.add(ambientLight, keyLight, fillLight, rimLight, hemisphereLight);

  const characterGroup = new THREE.Group();
  scene.add(characterGroup);
  let isModelLoaded = false;
  let currentRotX = 0;
  let currentRotY = 0;
  let targetRotX = 0;
  let targetRotY = 0;

  function resizeRendererToDisplaySize() {
    const width = wrapper.clientWidth;
    const height = wrapper.clientHeight;
    if (!width || !height) return;

    if (canvas.width !== Math.round(width * renderer.getPixelRatio())
      || canvas.height !== Math.round(height * renderer.getPixelRatio())) {
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      if (isModelLoaded) renderer.render(scene, camera);
    }
  }

  window.addEventListener('resize', resizeRendererToDisplaySize, { passive: true });
  if ('ResizeObserver' in window) {
    new ResizeObserver(resizeRendererToDisplaySize).observe(wrapper);
  }
  resizeRendererToDisplaySize();

  const loader = new GLTFLoader();
  const candidatePaths = [
    '/models/characters/penguin.glb',
    '/static/models/characters/penguin.glb',
    'models/characters/penguin.glb',
  ];

  function loadModel(pathIndex = 0) {
    if (pathIndex >= candidatePaths.length) {
      console.error('[Hero Character] Could not load penguin.glb from the configured paths.');
      if (loadingIndicator) {
        loadingIndicator.innerHTML = '<span style="color: #ff7777; font-size: 13px;">Could not load 3D character</span>';
      }
      return;
    }

    const path = candidatePaths[pathIndex];
    loader.load(
      path,
      (gltf) => {
        const model = gltf.scene;
        model.traverse((child) => {
          if (child.isMesh) {
            child.castShadow = true;
            if (child.material) child.material.needsUpdate = true;
          }
        });

        const bounds = new THREE.Box3().setFromObject(model);
        const size = bounds.getSize(new THREE.Vector3());
        const center = bounds.getCenter(new THREE.Vector3());
        model.position.set(-center.x, -center.y, -center.z);
        characterGroup.add(model);

        const shadow = new THREE.Mesh(
          new THREE.PlaneGeometry(size.x * 2.4, size.z * 2.4),
          new THREE.ShadowMaterial({ color: 0x000000, opacity: 0.16 }),
        );
        shadow.rotation.x = -Math.PI / 2;
        shadow.position.y = -size.y / 2 + 0.002;
        shadow.receiveShadow = true;
        scene.add(shadow);

        const halfFov = THREE.MathUtils.degToRad(camera.fov / 2);
        const verticalFit = size.y / (2 * Math.tan(halfFov) * 0.76);
        const horizontalFit = size.x / (2 * Math.tan(halfFov) * camera.aspect * 0.86);
        const cameraDistance = Math.max(verticalFit, horizontalFit, size.z * 1.6);
        camera.position.set(0, size.y * 0.12, cameraDistance);
        camera.lookAt(0, 0, 0);
        camera.updateProjectionMatrix();

        isModelLoaded = true;
        resizeRendererToDisplaySize();
        renderer.render(scene, camera);
        if (loadingIndicator) {
          loadingIndicator.style.opacity = '0';
          window.setTimeout(() => {
            loadingIndicator.style.display = 'none';
          }, 300);
        }
        console.info(`[Hero Character] Penguin loaded from ${path}`);
      },
      undefined,
      (error) => {
        console.warn(`[Hero Character] Could not load ${path}; trying fallback path.`, error);
        loadModel(pathIndex + 1);
      },
    );
  }

  loadModel();

  function onPointerMove(event) {
    if (!welcomeSection?.classList.contains('active') || reducedMotion.matches) return;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    targetRotY = THREE.MathUtils.clamp((event.clientX - rect.left - rect.width / 2) / rect.width, -0.5, 0.5) * 0.24;
    targetRotX = THREE.MathUtils.clamp((event.clientY - rect.top - rect.height / 2) / rect.height, -0.5, 0.5) * 0.12;
  }

  function resetPointerRotation() {
    targetRotX = 0;
    targetRotY = 0;
  }

  window.addEventListener('pointermove', onPointerMove, { passive: true });
  document.addEventListener('mouseleave', resetPointerRotation);
  window.addEventListener('blur', resetPointerRotation);
  reducedMotion.addEventListener('change', (event) => {
    if (event.matches) resetPointerRotation();
  });

  if (welcomeSection) {
    new MutationObserver(() => {
      if (welcomeSection.classList.contains('active')) resizeRendererToDisplaySize();
      else resetPointerRotation();
    }).observe(welcomeSection, { attributes: true, attributeFilter: ['class', 'style'] });
  }

  function renderLoop() {
    requestAnimationFrame(renderLoop);
    if (!welcomeSection?.classList.contains('active')) return;

    const rotationEase = 0.055;
    currentRotX += (targetRotX - currentRotX) * rotationEase;
    currentRotY += (targetRotY - currentRotY) * rotationEase;
    characterGroup.rotation.x = currentRotX;
    characterGroup.rotation.y = currentRotY;
    renderer.render(scene, camera);
  }

  renderLoop();
})();
