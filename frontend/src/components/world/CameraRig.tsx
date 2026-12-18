'use client';

import { useEffect, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';

export interface CameraRequest {
  position: [number, number, number];
  target: [number, number, number];
  nonce: number;
}

interface CameraRigProps {
  cameraRequest: CameraRequest;
  zoomDeltaRequest: { factor: number; nonce: number } | null;
}

export function CameraRig({ cameraRequest, zoomDeltaRequest }: CameraRigProps) {
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const { camera } = useThree();

  const animatingRef = useRef(false);
  const goalPosRef = useRef(new THREE.Vector3(...cameraRequest.position));
  const goalTargetRef = useRef(new THREE.Vector3(...cameraRequest.target));

  useEffect(() => {
    goalPosRef.current.set(...cameraRequest.position);
    goalTargetRef.current.set(...cameraRequest.target);
    animatingRef.current = true;
  }, [cameraRequest]);

  useEffect(() => {
    if (!zoomDeltaRequest || !controlsRef.current) return;
    const controls = controlsRef.current;
    const offset = camera.position.clone().sub(controls.target);
    const nextDist = THREE.MathUtils.clamp(offset.length() * zoomDeltaRequest.factor, 10, 62);
    offset.setLength(nextDist);
    goalPosRef.current.copy(controls.target).add(offset);
    goalTargetRef.current.copy(controls.target);
    animatingRef.current = true;
  }, [zoomDeltaRequest, camera]);

  useFrame((_, delta) => {
    const controls = controlsRef.current;
    if (!controls) return;

    if (animatingRef.current) {
      const alpha = 1 - Math.exp(-4.2 * Math.min(delta, 0.05));
      camera.position.lerp(goalPosRef.current, alpha);
      controls.target.lerp(goalTargetRef.current, alpha);
      if (
        camera.position.distanceTo(goalPosRef.current) < 0.08 &&
        controls.target.distanceTo(goalTargetRef.current) < 0.08
      ) {
        camera.position.copy(goalPosRef.current);
        controls.target.copy(goalTargetRef.current);
        animatingRef.current = false;
      }
    }

    controls.update();
  });

  return (
    <OrbitControls
      ref={controlsRef}
      enableDamping
      dampingFactor={0.07}
      maxPolarAngle={Math.PI / 2.18}
      minPolarAngle={0.22}
      minDistance={10}
      maxDistance={64}
      onStart={() => {
        // Yield immediately if user drags or zooms manually
        animatingRef.current = false;
      }}
    />
  );
}
