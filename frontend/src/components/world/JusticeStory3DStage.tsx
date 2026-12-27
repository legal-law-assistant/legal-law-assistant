'use client';

import { useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Sparkles } from '@react-three/drei';
import * as THREE from 'three';

interface Story3DStageProps {
  chapterIndex: number;
  elapsed: number;
  speaker: string;
}

function Character3D({
  name,
  position,
  bodyColor,
  accentColor,
  hairColor,
  hologram = false,
  speaking = false,
}: {
  name: string;
  position: [number, number, number];
  bodyColor: string;
  accentColor: string;
  hairColor: string;
  hologram?: boolean;
  speaking?: boolean;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Mesh>(null);
  const leftArmRef = useRef<THREE.Mesh>(null);
  const rightArmRef = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (groupRef.current) {
      groupRef.current.position.y = position[1] + Math.sin(t * 2.1 + position[0]) * (hologram ? 0.16 : 0.05);
    }
    if (headRef.current) {
      headRef.current.rotation.y = Math.sin(t * (speaking ? 2.8 : 0.9)) * (speaking ? 0.24 : 0.1);
    }
    if (leftArmRef.current && rightArmRef.current) {
      const wave = speaking ? Math.sin(t * 4.5) * 0.35 : Math.sin(t * 1.4) * 0.08;
      leftArmRef.current.rotation.z = 0.25 + wave;
      rightArmRef.current.rotation.z = -0.25 - wave;
    }
  });

  return (
    <group ref={groupRef} position={position} name={name}>
      {/* Speaking energy ring at feet */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <ringGeometry args={[0.55, speaking ? 0.85 : 0.68, 32]} />
        <meshBasicMaterial
          color={accentColor}
          transparent
          opacity={speaking ? 0.85 : 0.28}
          side={THREE.DoubleSide}
        />
      </mesh>
      {/* Legs / Base */}
      <mesh position={[0, 0.55, 0]} castShadow>
        <cylinderGeometry args={[0.24, 0.36, 1.1, 16]} />
        <meshStandardMaterial
          color={bodyColor}
          emissive={accentColor}
          emissiveIntensity={hologram ? 0.55 : speaking ? 0.25 : 0.08}
          transparent={hologram}
          opacity={hologram ? 0.78 : 1}
          roughness={0.35}
          metalness={0.3}
        />
      </mesh>
      {/* Torso */}
      <mesh position={[0, 1.45, 0]} castShadow>
        <capsuleGeometry args={[0.28, 0.52, 8, 16]} />
        <meshStandardMaterial
          color={bodyColor}
          emissive={accentColor}
          emissiveIntensity={hologram ? 0.65 : speaking ? 0.3 : 0.1}
          transparent={hologram}
          opacity={hologram ? 0.82 : 1}
          roughness={0.3}
          metalness={0.35}
        />
      </mesh>
      {/* Arms */}
      <mesh ref={leftArmRef} position={[-0.42, 1.4, 0]} castShadow>
        <capsuleGeometry args={[0.09, 0.45, 6, 10]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.35} />
      </mesh>
      <mesh ref={rightArmRef} position={[0.42, 1.4, 0]} castShadow>
        <capsuleGeometry args={[0.09, 0.45, 6, 10]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.35} />
      </mesh>
      {/* Head */}
      <mesh ref={headRef} position={[0, 2.15, 0]} castShadow>
        <sphereGeometry args={[0.27, 20, 20]} />
        <meshStandardMaterial
          color={hologram ? '#A5F3FC' : '#FDE6D8'}
          emissive={hologram ? accentColor : '#000000'}
          emissiveIntensity={hologram ? 0.5 : 0}
          roughness={0.4}
        />
      </mesh>
      {/* Hair / Crown */}
      <mesh position={[0, 2.26, -0.03]}>
        <sphereGeometry args={[0.29, 16, 16, 0, Math.PI * 2, 0, Math.PI * 0.58]} />
        <meshStandardMaterial color={hairColor} roughness={0.5} />
      </mesh>
    </group>
  );
}

function ScalesOfJustice3D({ position = [0, 3.2, -3] as [number, number, number], scale = 1 }) {
  const ref = useRef<THREE.Group>(null);
  useFrame(({ clock }) => {
    if (ref.current) {
      ref.current.rotation.y = Math.sin(clock.getElapsedTime() * 0.6) * 0.25;
    }
  });
  return (
    <group ref={ref} position={position} scale={scale}>
      <mesh>
        <cylinderGeometry args={[0.09, 0.14, 3.2, 16]} />
        <meshStandardMaterial color="#D6B36A" emissive="#D6B36A" emissiveIntensity={0.45} metalness={0.8} roughness={0.2} />
      </mesh>
      <mesh position={[0, 1.35, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.06, 0.06, 3.2, 12]} />
        <meshStandardMaterial color="#F4DDA8" emissive="#D6B36A" emissiveIntensity={0.55} metalness={0.85} roughness={0.2} />
      </mesh>
      <mesh position={[-1.45, 0.65, 0]}>
        <coneGeometry args={[0.55, 0.25, 24]} />
        <meshStandardMaterial color="#D6B36A" emissive="#F4DDA8" emissiveIntensity={0.4} metalness={0.8} roughness={0.25} />
      </mesh>
      <mesh position={[1.45, 0.65, 0]}>
        <coneGeometry args={[0.55, 0.25, 24]} />
        <meshStandardMaterial color="#D6B36A" emissive="#F4DDA8" emissiveIntensity={0.4} metalness={0.8} roughness={0.25} />
      </mesh>
    </group>
  );
}

function CinematicCamera({ chapterIndex, elapsed }: { chapterIndex: number; elapsed: number }) {
  const { camera } = useThree();
  const targetPos = useMemo(() => new THREE.Vector3(), []);
  const lookAtPos = useMemo(() => new THREE.Vector3(), []);

  useFrame((_, delta) => {
    const t = elapsed;
    const sway = Math.sin(t * 0.35) * 2.2;
    if (chapterIndex === 1) {
      targetPos.set(sway, 3.2, 11.5 - ((t % 50) / 50) * 3.5);
      lookAtPos.set(0, 2.2, -2);
    } else if (chapterIndex === 2) {
      targetPos.set(Math.sin(t * 0.25) * 6, 4.2, 10.5);
      lookAtPos.set(0, 2.4, -1.5);
    } else if (chapterIndex === 3) {
      targetPos.set(Math.cos(t * 0.3) * 8, 3.8, Math.sin(t * 0.3) * 8 + 4);
      lookAtPos.set(0, 2.6, 0);
    } else if (chapterIndex === 4) {
      targetPos.set(sway * 1.4, 3.5, 11 - ((t - 150) / 55) * 3);
      lookAtPos.set(0, 2.2, -1);
    } else if (chapterIndex === 5) {
      targetPos.set(-3.5 + sway * 0.8, 3.3, 9.8);
      lookAtPos.set(0, 2.3, -1);
    } else {
      targetPos.set(Math.sin(t * 0.22) * 7, 4.8, 12.5);
      lookAtPos.set(0, 2.6, -2);
    }
    const alpha = 1 - Math.exp(-2.2 * Math.min(delta, 0.05));
    camera.position.lerp(targetPos, alpha);
    camera.lookAt(lookAtPos);
  });

  return null;
}

function ChapterArchitecture({ chapterIndex }: { chapterIndex: number }) {
  const coreRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (coreRef.current) {
      coreRef.current.rotation.y = t * 0.55;
      coreRef.current.rotation.x = t * 0.25;
    }
    if (ringRef.current) {
      ringRef.current.rotation.z = t * 0.7;
    }
  });

  if (chapterIndex === 1) {
    return (
      <group>
        {/* Justice Gate Arch */}
        <mesh position={[0, 3.6, -4]}>
          <torusGeometry args={[4.2, 0.24, 16, 64, Math.PI]} />
          <meshStandardMaterial color="#8B5CF6" emissive="#35D9F2" emissiveIntensity={0.75} metalness={0.7} roughness={0.2} />
        </mesh>
        <ScalesOfJustice3D position={[0, 4.4, -4]} scale={0.95} />
      </group>
    );
  }
  if (chapterIndex === 2) {
    return (
      <group>
        {/* Towering 3D Legal Library Shelves */}
        {[-5.5, -3.2, 3.2, 5.5].map((x, idx) => (
          <mesh key={idx} position={[x, 3.2, -4.5]}>
            <boxGeometry args={[1.4, 6.4, 0.6]} />
            <meshStandardMaterial color="#21123F" emissive="#6366F1" emissiveIntensity={0.25} />
          </mesh>
        ))}
        {[-2.2, 0, 2.2].map((x, idx) => (
          <mesh key={idx} position={[x, 3.5 + (idx % 2) * 0.8, -2.5]} rotation={[0.2, idx * 0.6, 0]}>
            <boxGeometry args={[0.7, 0.95, 0.12]} />
            <meshStandardMaterial color="#D6B36A" emissive="#35D9F2" emissiveIntensity={0.55} />
          </mesh>
        ))}
      </group>
    );
  }
  if (chapterIndex === 3) {
    return (
      <group position={[0, 3.4, -2.5]}>
        {/* AI Intelligence Core */}
        <mesh ref={coreRef}>
          <icosahedronGeometry args={[1.65, 2]} />
          <meshStandardMaterial color="#8B5CF6" emissive="#35D9F2" emissiveIntensity={0.85} wireframe />
        </mesh>
        <mesh ref={ringRef} rotation={[Math.PI / 3, 0, 0]}>
          <torusGeometry args={[2.7, 0.07, 12, 64]} />
          <meshStandardMaterial color="#35D9F2" emissive="#35D9F2" emissiveIntensity={0.9} />
        </mesh>
      </group>
    );
  }
  if (chapterIndex === 4) {
    return (
      <group>
        {/* RAG Knowledge Network Nodes */}
        {[
          [-3.8, 3.2, -3.5],
          [-1.5, 4.4, -4.2],
          [1.6, 3.8, -4.0],
          [3.8, 2.8, -3.2],
          [0, 2.5, -5.0],
        ].map(([x, y, z], idx) => (
          <mesh key={idx} position={[x, y, z]}>
            <octahedronGeometry args={[0.55, 0]} />
            <meshStandardMaterial color="#6366F1" emissive="#35D9F2" emissiveIntensity={0.8} />
          </mesh>
        ))}
      </group>
    );
  }
  if (chapterIndex === 5) {
    return (
      <group position={[0, 3.0, -3.2]}>
        {/* Citation Verification Hologram Chamber */}
        <mesh ref={ringRef}>
          <torusGeometry args={[2.6, 0.1, 16, 64]} />
          <meshStandardMaterial color="#34D399" emissive="#34D399" emissiveIntensity={0.85} />
        </mesh>
        <mesh>
          <boxGeometry args={[2.4, 1.5, 0.08]} />
          <meshStandardMaterial color="#10B981" emissive="#35D9F2" emissiveIntensity={0.45} transparent opacity={0.45} />
        </mesh>
      </group>
    );
  }
  return (
    <group>
      {/* Justice Hall Grand Scales */}
      <ScalesOfJustice3D position={[0, 4.2, -4.2]} scale={1.35} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, -4.2]}>
        <ringGeometry args={[3.4, 4.6, 48]} />
        <meshBasicMaterial color="#D6B36A" transparent opacity={0.4} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}

export function JusticeStory3DStage({ chapterIndex, elapsed, speaker }: Story3DStageProps) {
  return (
    <div className="absolute inset-0 z-0 pointer-events-none">
      <Canvas
        shadows
        dpr={[1, 1.5]}
        camera={{ position: [0, 3.4, 11.5], fov: 44, near: 0.3, far: 140 }}
        gl={{ antialias: true, powerPreference: 'high-performance' }}
      >
        <color attach="background" args={['#080B1E']} />
        <fogExp2 attach="fog" args={['#160E33', 0.032]} />

        <hemisphereLight args={['#DDD6FE', '#080B1E', 1.1]} />
        <directionalLight position={[8, 14, 10]} intensity={1.6} color="#F4DDA8" castShadow />
        <pointLight position={[-6, 5, 2]} intensity={2.2} color="#8B5CF6" />
        <pointLight position={[6, 5, 2]} intensity={2.2} color="#35D9F2" />

        {/* Reflective Mystical Ground */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
          <circleGeometry args={[36, 64]} />
          <meshStandardMaterial color="#100C2A" roughness={0.35} metalness={0.45} />
        </mesh>
        <gridHelper args={[48, 32, '#6366F1', '#21123F']} position={[0, 0.02, 0]} />

        <Sparkles count={90} scale={[22, 10, 18]} size={2.4} speed={0.45} color="#35D9F2" />
        <Sparkles count={45} scale={[18, 8, 16]} size={2.2} speed={0.35} color="#D6B36A" />

        <CinematicCamera chapterIndex={chapterIndex} elapsed={elapsed} />
        <ChapterArchitecture chapterIndex={chapterIndex} />

        {/* 5 Persistent 3D Characters */}
        <Character3D
          name="An"
          position={[-2.2, 0, 1.2]}
          bodyColor="#E2E8F0"
          accentColor="#38BDF8"
          hairColor="#1E293B"
          speaking={speaker === 'An'}
        />
        <Character3D
          name="AURA"
          position={[2.2, 0.15, 0.8]}
          bodyColor="#35D9F2"
          accentColor="#35D9F2"
          hairColor="#BAE6FD"
          hologram
          speaking={speaker === 'AURA'}
        />
        {(chapterIndex === 2 || chapterIndex === 6) && (
          <Character3D
            name="Minh"
            position={[0, 0, -0.8]}
            bodyColor="#312E81"
            accentColor="#D6B36A"
            hairColor="#CBD5E1"
            speaking={speaker === 'Minh'}
          />
        )}
        {chapterIndex === 4 && (
          <Character3D
            name="Kết Nối"
            position={[0, 0.25, -0.6]}
            bodyColor="#6366F1"
            accentColor="#35D9F2"
            hairColor="#818CF8"
            hologram
            speaking={speaker === 'Kết Nối'}
          />
        )}
        {(chapterIndex === 5 || chapterIndex === 6) && (
          <Character3D
            name="CITA"
            position={[chapterIndex === 6 ? -4.2 : 0, 0, -0.6]}
            bodyColor="#1E293B"
            accentColor="#34D399"
            hairColor="#0F172A"
            speaking={speaker === 'CITA'}
          />
        )}
      </Canvas>
    </div>
  );
}
