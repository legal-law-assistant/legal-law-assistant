'use client';

import { useEffect, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import * as THREE from 'three';
import type { AgentAnimationState } from '../../data/worldData';

interface AiAssistantCharacterProps {
  targetPosition: [number, number, number];
  lookTarget: [number, number, number];
  animationState: AgentAnimationState;
  onSelect: () => void;
  onAnimationChange?: (state: AgentAnimationState) => void;
}

export function AiAssistantCharacter({
  targetPosition,
  lookTarget,
  animationState,
  onSelect,
  onAnimationChange,
}: AiAssistantCharacterProps) {
  const rootRef = useRef<THREE.Group>(null);
  const bodyRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Group>(null);
  const leftArmRef = useRef<THREE.Group>(null);
  const rightArmRef = useRef<THREE.Group>(null);
  const leftLegRef = useRef<THREE.Mesh>(null);
  const rightLegRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const tabletRef = useRef<THREE.Group>(null);

  const currentPosRef = useRef(new THREE.Vector3(...targetPosition));
  const goalPosRef = useRef(new THREE.Vector3(...targetPosition));
  const lookAtVec = useRef(new THREE.Vector3(...lookTarget));
  const internalStateRef = useRef<AgentAnimationState>(animationState);

  useEffect(() => {
    goalPosRef.current.set(...targetPosition);
    lookAtVec.current.set(...lookTarget);
  }, [targetPosition, lookTarget]);

  useEffect(() => {
    internalStateRef.current = animationState;
  }, [animationState]);

  useFrame(({ clock }, delta) => {
    const t = clock.getElapsedTime();
    const root = rootRef.current;
    if (!root) return;

    const dist = currentPosRef.current.distanceTo(goalPosRef.current);
    const isWalking = dist > 0.14;

    if (isWalking) {
      const moveStep = Math.min(dist, delta * 7.5);
      const dir = goalPosRef.current.clone().sub(currentPosRef.current).normalize();
      currentPosRef.current.addScaledVector(dir, moveStep);
      const yaw = Math.atan2(dir.x, dir.z);
      root.rotation.y = THREE.MathUtils.lerp(root.rotation.y, yaw, 0.14);
      if (internalStateRef.current !== 'walking') {
        internalStateRef.current = 'walking';
        queueMicrotask(() => onAnimationChange?.('walking'));
      }
    } else {
      currentPosRef.current.copy(goalPosRef.current);
      if (internalStateRef.current === 'walking') {
        const nextAnim: AgentAnimationState = animationState === 'walking' ? 'pointing' : animationState;
        internalStateRef.current = nextAnim;
        queueMicrotask(() => onAnimationChange?.(nextAnim));
      }
      const dx = lookAtVec.current.x - currentPosRef.current.x;
      const dz = lookAtVec.current.z - currentPosRef.current.z;
      const desiredYaw = Math.atan2(dx, dz);
      root.rotation.y = THREE.MathUtils.lerp(root.rotation.y, desiredYaw, 0.08);
    }

    root.position.copy(currentPosRef.current);

    const activeAnim = isWalking ? 'walking' : internalStateRef.current;

    if (ringRef.current) {
      ringRef.current.rotation.z = t * 0.9;
    }

    if (bodyRef.current) {
      const bob = activeAnim === 'walking' ? Math.abs(Math.sin(t * 9)) * 0.08 : Math.sin(t * 2.2) * 0.05;
      bodyRef.current.position.y = 0.06 + bob;
    }

    if (headRef.current) {
      if (activeAnim === 'greeting') {
        headRef.current.rotation.z = Math.sin(t * 3.5) * 0.08;
        headRef.current.rotation.x = Math.sin(t * 2.2) * 0.06;
      } else if (activeAnim === 'explaining') {
        headRef.current.rotation.y = Math.sin(t * 2.1) * 0.14;
        headRef.current.rotation.x = Math.sin(t * 3.0) * 0.05;
      } else {
        headRef.current.rotation.set(0, Math.sin(t * 1.1) * 0.08, 0);
      }
    }

    if (leftArmRef.current && rightArmRef.current) {
      if (activeAnim === 'walking') {
        leftArmRef.current.rotation.set(Math.sin(t * 9) * 0.5, 0, 0.12);
        rightArmRef.current.rotation.set(-Math.sin(t * 9) * 0.5, 0, -0.12);
      } else if (activeAnim === 'greeting') {
        leftArmRef.current.rotation.set(-0.15, 0, 0.15);
        rightArmRef.current.rotation.set(-2.25, 0, -0.35 - Math.sin(t * 7) * 0.35);
      } else if (activeAnim === 'pointing') {
        leftArmRef.current.rotation.set(-0.2, 0, 0.14);
        rightArmRef.current.rotation.set(-1.35 + Math.sin(t * 3.2) * 0.06, 0, -0.18);
      } else if (activeAnim === 'explaining') {
        leftArmRef.current.rotation.set(-0.85 + Math.sin(t * 3.6) * 0.2, 0.25, 0.25);
        rightArmRef.current.rotation.set(-0.85 - Math.sin(t * 3.6) * 0.2, -0.25, -0.25);
      } else {
        // idle
        leftArmRef.current.rotation.set(Math.sin(t * 1.8) * 0.05, 0, 0.12);
        rightArmRef.current.rotation.set(-Math.sin(t * 1.8) * 0.05, 0, -0.12);
      }
    }

    if (leftLegRef.current && rightLegRef.current) {
      if (activeAnim === 'walking') {
        leftLegRef.current.rotation.x = -Math.sin(t * 9) * 0.48;
        rightLegRef.current.rotation.x = Math.sin(t * 9) * 0.48;
      } else {
        leftLegRef.current.rotation.x = THREE.MathUtils.lerp(leftLegRef.current.rotation.x, 0, 0.18);
        rightLegRef.current.rotation.x = THREE.MathUtils.lerp(rightLegRef.current.rotation.x, 0, 0.18);
      }
    }

    if (tabletRef.current) {
      tabletRef.current.visible = activeAnim === 'explaining' || activeAnim === 'pointing';
      tabletRef.current.position.y = 1.45 + Math.sin(t * 2.8) * 0.04;
    }
  });

  return (
    <group
      ref={rootRef}
      position={targetPosition}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
      onPointerOver={(e) => {
        e.stopPropagation();
        document.body.style.cursor = 'pointer';
      }}
      onPointerOut={() => {
        document.body.style.cursor = 'auto';
      }}
    >
      {/* Glowing Base Hologram Ring */}
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
        <ringGeometry args={[0.7, 0.88, 32]} />
        <meshBasicMaterial color="#22D3EE" transparent opacity={0.75} side={THREE.DoubleSide} />
      </mesh>

      <group ref={bodyRef}>
        {/* Legs */}
        <mesh ref={leftLegRef} position={[-0.2, 0.42, 0]} castShadow>
          <capsuleGeometry args={[0.11, 0.52, 6, 12]} />
          <meshStandardMaterial color="#0F2544" roughness={0.35} metalness={0.45} />
        </mesh>
        <mesh ref={rightLegRef} position={[0.2, 0.42, 0]} castShadow>
          <capsuleGeometry args={[0.11, 0.52, 6, 12]} />
          <meshStandardMaterial color="#0F2544" roughness={0.35} metalness={0.45} />
        </mesh>

        {/* Sleek Torso Suit (White + Navy + Gold Trim) */}
        <mesh position={[0, 1.18, 0]} castShadow>
          <cylinderGeometry args={[0.34, 0.25, 0.86, 16]} />
          <meshStandardMaterial color="#F8FAFC" roughness={0.25} metalness={0.25} />
        </mesh>
        <mesh position={[0, 1.24, 0.22]}>
          <octahedronGeometry args={[0.11, 0]} />
          <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={1.6} />
        </mesh>
        <mesh position={[0, 0.85, 0]}>
          <cylinderGeometry args={[0.27, 0.27, 0.1, 16]} />
          <meshStandardMaterial color="#D4AF37" roughness={0.3} metalness={0.75} />
        </mesh>

        {/* Articulated Arms */}
        <group ref={leftArmRef} position={[-0.44, 1.48, 0]}>
          <mesh position={[0, -0.26, 0]} castShadow>
            <capsuleGeometry args={[0.09, 0.44, 6, 10]} />
            <meshStandardMaterial color="#E2E8F0" roughness={0.3} metalness={0.3} />
          </mesh>
          <mesh position={[0, -0.54, 0]}>
            <sphereGeometry args={[0.09, 10, 10]} />
            <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={0.6} />
          </mesh>
        </group>

        <group ref={rightArmRef} position={[0.44, 1.48, 0]}>
          <mesh position={[0, -0.26, 0]} castShadow>
            <capsuleGeometry args={[0.09, 0.44, 6, 10]} />
            <meshStandardMaterial color="#E2E8F0" roughness={0.3} metalness={0.3} />
          </mesh>
          <mesh position={[0, -0.54, 0]}>
            <sphereGeometry args={[0.09, 10, 10]} />
            <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={0.6} />
          </mesh>
        </group>

        {/* Head & Visor */}
        <group ref={headRef} position={[0, 1.88, 0]}>
          <mesh castShadow>
            <sphereGeometry args={[0.27, 20, 20]} />
            <meshStandardMaterial color="#F8FAFC" roughness={0.2} metalness={0.25} />
          </mesh>
          <mesh position={[0, 0.02, 0.18]}>
            <boxGeometry args={[0.34, 0.14, 0.16]} />
            <meshStandardMaterial color="#06122B" emissive="#22D3EE" emissiveIntensity={0.85} roughness={0.15} />
          </mesh>
          {/* Floating Gold Tech Halo */}
          <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, 0.34, 0]}>
            <torusGeometry args={[0.24, 0.025, 10, 28]} />
            <meshStandardMaterial color="#D4AF37" emissive="#D4AF37" emissiveIntensity={0.45} metalness={0.8} />
          </mesh>
        </group>

        {/* Floating Hologram Tablet */}
        <group ref={tabletRef} position={[0.55, 1.45, 0.45]} rotation={[-0.25, -0.4, 0]}>
          <mesh>
            <boxGeometry args={[0.42, 0.3, 0.025]} />
            <meshStandardMaterial color="#0A1938" emissive="#22D3EE" emissiveIntensity={0.55} transparent opacity={0.88} />
          </mesh>
        </group>
      </group>

      <Html position={[0, 2.55, 0]} center distanceFactor={28}>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
          className="px-2.5 py-1 rounded-full text-[10px] font-bold tracking-wide bg-[#06122B]/90 text-[#22D3EE] border border-[#22D3EE]/60 shadow-cyanGlow whitespace-nowrap hover:bg-[#0F2544] transition"
        >
          AI Guide · Legal Assistant
        </button>
      </Html>
    </group>
  );
}
