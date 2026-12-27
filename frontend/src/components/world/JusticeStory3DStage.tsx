'use client';

import { useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Sparkles, Stars } from '@react-three/drei';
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
  const auraRef = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (groupRef.current) {
      groupRef.current.position.y =
        position[1] + Math.sin(t * 2.0 + position[0]) * (hologram ? 0.16 : 0.045);
    }
    if (headRef.current) {
      headRef.current.rotation.y =
        Math.sin(t * (speaking ? 2.6 : 0.85)) * (speaking ? 0.25 : 0.09);
    }
    if (leftArmRef.current && rightArmRef.current) {
      const wave = speaking ? Math.sin(t * 4.2) * 0.34 : Math.sin(t * 1.3) * 0.07;
      leftArmRef.current.rotation.z = 0.26 + wave;
      rightArmRef.current.rotation.z = -0.26 - wave;
    }
    if (auraRef.current) {
      const pulse = speaking ? 1.12 + Math.sin(t * 5) * 0.12 : 1;
      auraRef.current.scale.set(pulse, pulse, 1);
      auraRef.current.rotation.z = t * (speaking ? 0.9 : 0.25);
    }
  });

  return (
    <group ref={groupRef} position={position} name={name}>
      {/* Glowing cosmic aura ring at feet */}
      <mesh ref={auraRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <ringGeometry args={[0.52, speaking ? 0.92 : 0.68, 36]} />
        <meshBasicMaterial
          color={accentColor}
          transparent
          opacity={speaking ? 0.9 : 0.26}
          side={THREE.DoubleSide}
        />
      </mesh>
      {/* Speaking light column */}
      {speaking && (
        <mesh position={[0, 1.4, 0]}>
          <cylinderGeometry args={[0.75, 0.95, 2.9, 24, 1, true]} />
          <meshBasicMaterial
            color={accentColor}
            transparent
            opacity={0.1}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      )}
      {/* Legs / Lower Robe */}
      <mesh position={[0, 0.55, 0]} castShadow>
        <cylinderGeometry args={[0.24, 0.36, 1.1, 18]} />
        <meshStandardMaterial
          color={bodyColor}
          emissive={accentColor}
          emissiveIntensity={hologram ? 0.65 : speaking ? 0.3 : 0.08}
          transparent={hologram}
          opacity={hologram ? 0.78 : 1}
          roughness={0.3}
          metalness={0.35}
        />
      </mesh>
      {/* Torso */}
      <mesh position={[0, 1.45, 0]} castShadow>
        <capsuleGeometry args={[0.28, 0.52, 8, 18]} />
        <meshStandardMaterial
          color={bodyColor}
          emissive={accentColor}
          emissiveIntensity={hologram ? 0.72 : speaking ? 0.35 : 0.12}
          transparent={hologram}
          opacity={hologram ? 0.84 : 1}
          roughness={0.28}
          metalness={0.38}
        />
      </mesh>
      {/* Arms */}
      <mesh ref={leftArmRef} position={[-0.42, 1.4, 0]} castShadow>
        <capsuleGeometry args={[0.09, 0.45, 6, 10]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.4} />
      </mesh>
      <mesh ref={rightArmRef} position={[0.42, 1.4, 0]} castShadow>
        <capsuleGeometry args={[0.09, 0.45, 6, 10]} />
        <meshStandardMaterial color={accentColor} emissive={accentColor} emissiveIntensity={0.4} />
      </mesh>
      {/* Head */}
      <mesh ref={headRef} position={[0, 2.15, 0]} castShadow>
        <sphereGeometry args={[0.27, 20, 20]} />
        <meshStandardMaterial
          color={hologram ? '#CFFAFE' : '#FDE6D8'}
          emissive={hologram ? accentColor : '#000000'}
          emissiveIntensity={hologram ? 0.55 : 0}
          roughness={0.38}
        />
      </mesh>
      {/* Hair / Crown */}
      <mesh position={[0, 2.26, -0.03]}>
        <sphereGeometry args={[0.29, 16, 16, 0, Math.PI * 2, 0, Math.PI * 0.58]} />
        <meshStandardMaterial color={hairColor} roughness={0.45} />
      </mesh>
    </group>
  );
}

function GalaxyNebulaBackdrop({ chapterIndex }: { chapterIndex: number }) {
  const ring1 = useRef<THREE.Mesh>(null);
  const ring2 = useRef<THREE.Mesh>(null);
  const palette = useMemo(() => {
    const map: Record<number, { primary: string; secondary: string }> = {
      1: { primary: '#A855F7', secondary: '#F59E0B' },
      2: { primary: '#38BDF8', secondary: '#8B5CF6' },
      3: { primary: '#06B6D4', secondary: '#A855F7' },
      4: { primary: '#8B5CF6', secondary: '#06B6D4' },
      5: { primary: '#10B981', secondary: '#06B6D4' },
      6: { primary: '#F59E0B', secondary: '#7C3AED' },
    };
    return map[chapterIndex] || map[1];
  }, [chapterIndex]);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (ring1.current) {
      ring1.current.rotation.z = t * 0.06;
    }
    if (ring2.current) {
      ring2.current.rotation.z = -t * 0.04;
    }
  });

  return (
    <group position={[0, 5.5, -18]}>
      <mesh ref={ring1}>
        <torusGeometry args={[12, 0.35, 16, 80]} />
        <meshBasicMaterial color={palette.primary} transparent opacity={0.18} />
      </mesh>
      <mesh ref={ring2} rotation={[0.45, 0.2, 0]}>
        <torusGeometry args={[9.5, 0.25, 16, 72]} />
        <meshBasicMaterial color={palette.secondary} transparent opacity={0.22} />
      </mesh>
    </group>
  );
}

function ScalesOfJustice3D({
  position = [0, 3.2, -3] as [number, number, number],
  scale = 1,
}) {
  const ref = useRef<THREE.Group>(null);
  useFrame(({ clock }) => {
    if (ref.current) {
      ref.current.rotation.y = Math.sin(clock.getElapsedTime() * 0.45) * 0.28;
    }
  });
  return (
    <group ref={ref} position={position} scale={scale}>
      <mesh position={[0, 0, 0]}>
        <cylinderGeometry args={[0.09, 0.14, 2.8, 16]} />
        <meshStandardMaterial color="#FCD34D" emissive="#F59E0B" emissiveIntensity={0.6} metalness={0.85} roughness={0.18} />
      </mesh>
      <mesh position={[0, 1.2, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.06, 0.06, 3.0, 12]} />
        <meshStandardMaterial color="#FCD34D" emissive="#F59E0B" emissiveIntensity={0.65} metalness={0.85} roughness={0.18} />
      </mesh>
      {[-1.35, 1.35].map((x) => (
        <group key={x} position={[x, 0.45, 0]}>
          <mesh position={[0, 0.42, 0]}>
            <cylinderGeometry args={[0.02, 0.02, 0.82, 8]} />
            <meshStandardMaterial color="#FDE68A" emissive="#F59E0B" emissiveIntensity={0.45} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[0.55, 0.34, 0.12, 24]} />
            <meshStandardMaterial color="#F59E0B" emissive="#D97706" emissiveIntensity={0.55} metalness={0.85} roughness={0.15} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

function ChapterArchitecture({ chapterIndex }: { chapterIndex: number }) {
  const groupRef = useRef<THREE.Group>(null);
  const scanRef = useRef<THREE.Mesh>(null);

  const books = useMemo(
    () =>
      Array.from({ length: 16 }, (_, i) => ({
        x: Math.cos((i / 16) * Math.PI * 2) * 5.2,
        y: 1.4 + (i % 4) * 1.1,
        z: Math.sin((i / 16) * Math.PI * 2) * 4.2 - 3.5,
        rot: i * 0.45,
      })),
    []
  );

  const ragNodes = useMemo(
    () =>
      Array.from({ length: 12 }, (_, i) => ({
        x: Math.cos((i / 12) * Math.PI * 2) * 5.0,
        y: 0.6 + (i % 3) * 1.35,
        z: Math.sin((i / 12) * Math.PI * 2) * 4.4 - 3.5,
      })),
    []
  );

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (groupRef.current) {
      if (chapterIndex === 3 || chapterIndex === 4) {
        groupRef.current.rotation.y = t * 0.14;
      } else {
        groupRef.current.rotation.y = 0;
      }
    }
    if (scanRef.current) {
      scanRef.current.position.y = 1.8 + Math.sin(t * 2.2) * 1.25;
    }
  });

  if (chapterIndex === 1) {
    // Chương 1: Justice Gate — Ornate Golden Cosmic Arch + Futuristic City Spires
    return (
      <group>
        <mesh position={[0, 3.0, -4.5]}>
          <torusGeometry args={[3.9, 0.24, 20, 64, Math.PI]} />
          <meshStandardMaterial color="#FCD34D" emissive="#F59E0B" emissiveIntensity={0.85} metalness={0.85} roughness={0.18} />
        </mesh>
        <mesh position={[0, 3.0, -4.65]}>
          <torusGeometry args={[4.4, 0.08, 16, 64, Math.PI]} />
          <meshStandardMaterial color="#A855F7" emissive="#A855F7" emissiveIntensity={0.9} />
        </mesh>
        {[-3.9, 3.9].map((x) => (
          <mesh key={x} position={[x, 1.5, -4.5]}>
            <cylinderGeometry args={[0.32, 0.42, 3.0, 16]} />
            <meshStandardMaterial color="#1E1B4B" emissive="#F59E0B" emissiveIntensity={0.35} metalness={0.6} />
          </mesh>
        ))}
        {/* Futuristic Galaxy City Spires */}
        {[-8, -6.2, 6.2, 8].map((x, idx) => (
          <mesh key={x} position={[x, 2.2 + (idx % 2) * 1.2, -9]}>
            <boxGeometry args={[0.9, 4.4 + (idx % 2) * 2.4, 0.9]} />
            <meshStandardMaterial color="#0F172A" emissive="#38BDF8" emissiveIntensity={0.28} />
          </mesh>
        ))}
        <ScalesOfJustice3D position={[0, 3.5, -4.4]} scale={0.95} />
      </group>
    );
  }

  if (chapterIndex === 2) {
    // Chương 2: Legal Library — Multi-tier glowing bookshelves + floating books + cyan dome
    return (
      <group>
        <mesh position={[0, 7.2, -4]} rotation={[Math.PI / 2, 0, 0]}>
          <ringGeometry args={[2.2, 5.5, 40]} />
          <meshBasicMaterial color="#06B6D4" transparent opacity={0.28} side={THREE.DoubleSide} />
        </mesh>
        {[-5.4, -2.8, 2.8, 5.4].map((x) => (
          <mesh key={x} position={[x, 2.8, -5.8]}>
            <boxGeometry args={[1.6, 5.6, 0.55]} />
            <meshStandardMaterial color="#1E1B4B" emissive="#38BDF8" emissiveIntensity={0.28} />
          </mesh>
        ))}
        {books.map((b, idx) => (
          <mesh key={idx} position={[b.x, b.y, b.z]} rotation={[0.25, b.rot, 0.12]}>
            <boxGeometry args={[0.62, 0.09, 0.44]} />
            <meshStandardMaterial
              color={idx % 2 === 0 ? '#38BDF8' : '#FCD34D'}
              emissive={idx % 2 === 0 ? '#06B6D4' : '#F59E0B'}
              emissiveIntensity={0.7}
            />
          </mesh>
        ))}
      </group>
    );
  }

  if (chapterIndex === 3) {
    // Chương 3: AI Intelligence Center — Galaxy AI Neural Sphere + Holographic UI Panels
    return (
      <group ref={groupRef} position={[0, 2.6, -4.2]}>
        <mesh>
          <icosahedronGeometry args={[1.65, 2]} />
          <meshStandardMaterial color="#06B6D4" emissive="#38BDF8" emissiveIntensity={0.95} wireframe />
        </mesh>
        <mesh>
          <sphereGeometry args={[0.95, 24, 24]} />
          <meshStandardMaterial color="#A855F7" emissive="#C084FC" emissiveIntensity={0.85} transparent opacity={0.75} />
        </mesh>
        {[2.4, 3.2].map((r, idx) => (
          <mesh key={r} rotation={[idx === 0 ? 0.65 : -0.5, 0.3, 0]}>
            <torusGeometry args={[r, 0.045, 12, 64]} />
            <meshStandardMaterial color={idx === 0 ? '#F59E0B' : '#38BDF8'} emissive={idx === 0 ? '#F59E0B' : '#06B6D4'} emissiveIntensity={0.9} />
          </mesh>
        ))}
      </group>
    );
  }

  if (chapterIndex === 4) {
    // Chương 4: RAG Knowledge Network — Orbital Purple/Cyan Node Domes + Data Ring
    return (
      <group ref={groupRef} position={[0, 1.5, -3.2]}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.4, 0]}>
          <ringGeometry args={[1.8, 5.2, 48]} />
          <meshBasicMaterial color="#06B6D4" transparent opacity={0.24} side={THREE.DoubleSide} />
        </mesh>
        {ragNodes.map((n, idx) => (
          <mesh key={idx} position={[n.x, n.y, n.z]}>
            <octahedronGeometry args={[0.42, 0]} />
            <meshStandardMaterial
              color={idx % 2 === 0 ? '#A855F7' : '#06B6D4'}
              emissive={idx % 2 === 0 ? '#9333EA' : '#06B6D4'}
              emissiveIntensity={0.85}
            />
          </mesh>
        ))}
      </group>
    );
  }

  if (chapterIndex === 5) {
    // Chương 5: Citation Verification Chamber — Emerald/Cyan Hologram + Laser Scan
    return (
      <group position={[0, 0, -4.5]}>
        <mesh position={[0, 2.2, 0]}>
          <cylinderGeometry args={[2.3, 2.5, 4.4, 28, 1, true]} />
          <meshStandardMaterial
            color="#10B981"
            emissive="#10B981"
            emissiveIntensity={0.45}
            transparent
            opacity={0.18}
            side={THREE.DoubleSide}
          />
        </mesh>
        {/* Scanning laser ring */}
        <mesh ref={scanRef} position={[0, 2.0, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[2.1, 0.05, 12, 48]} />
          <meshStandardMaterial color="#34D399" emissive="#10B981" emissiveIntensity={1.2} />
        </mesh>
        {/* 4 Status Beacons: VALID / PARTIALLY_VALID / INVALID / INSUFFICIENT_EVIDENCE */}
        {[
          { x: -3.2, color: '#10B981' },
          { x: -1.1, color: '#F59E0B' },
          { x: 1.1, color: '#EF4444' },
          { x: 3.2, color: '#94A3B8' },
        ].map((b) => (
          <mesh key={b.x} position={[b.x, 3.6, 0.4]}>
            <boxGeometry args={[0.85, 0.42, 0.08]} />
            <meshStandardMaterial color={b.color} emissive={b.color} emissiveIntensity={0.8} />
          </mesh>
        ))}
        <ScalesOfJustice3D position={[0, 2.6, 0]} scale={0.78} />
      </group>
    );
  }

  // Chương 6: Justice Hall — Grand Golden Scales + Cosmic Crescent Halo
  return (
    <group>
      <mesh position={[0, 4.0, -6.5]}>
        <torusGeometry args={[5.2, 0.14, 16, 72]} />
        <meshStandardMaterial color="#FCD34D" emissive="#F59E0B" emissiveIntensity={0.9} metalness={0.85} />
      </mesh>
      <ScalesOfJustice3D position={[0, 3.6, -5.2]} scale={1.45} />
      {[-5.5, -3.2, 3.2, 5.5].map((x) => (
        <mesh key={x} position={[x, 2.8, -6.8]}>
          <cylinderGeometry args={[0.3, 0.36, 5.6, 16]} />
          <meshStandardMaterial color="#1E1B4B" emissive="#F59E0B" emissiveIntensity={0.35} metalness={0.7} />
        </mesh>
      ))}
    </group>
  );
}

function CinematicCamera({ chapterIndex, elapsed }: { chapterIndex: number; elapsed: number }) {
  const { camera } = useThree();
  useFrame(() => {
    const t = elapsed * 0.2;
    const targets: Record<number, [number, number, number]> = {
      1: [Math.sin(t) * 1.4, 2.45, 7.3],
      2: [Math.sin(t * 0.85) * 2.0, 2.85, 7.6],
      3: [Math.cos(t) * 2.2, 2.75, 7.0],
      4: [Math.sin(t * 1.1) * 2.5, 2.95, 7.5],
      5: [Math.cos(t * 0.8) * 1.7, 2.55, 7.1],
      6: [Math.sin(t * 0.65) * 3.0, 3.15, 8.6],
    };
    const [tx, ty, tz] = targets[chapterIndex] || [0, 2.5, 7.5];
    camera.position.lerp(new THREE.Vector3(tx, ty, tz), 0.04);
    camera.lookAt(0, 1.9, -2.5);
  });
  return null;
}

export function JusticeStory3DStage({ chapterIndex, elapsed, speaker }: Story3DStageProps) {
  const showMinh = chapterIndex === 2 || chapterIndex === 6;
  const showKetNoi = chapterIndex === 4 || chapterIndex === 6;
  const showCita = chapterIndex === 5 || chapterIndex === 6;

  return (
    <div className="absolute inset-0">
      <Canvas camera={{ position: [0, 2.5, 7.6], fov: 48 }} dpr={[1, 1.5]}>
        <color attach="background" args={['#040718']} />
        <fog attach="fog" args={['#040718', 11, 32]} />
        <ambientLight intensity={0.62} />
        <pointLight position={[0, 7, 3]} intensity={2.4} color="#06B6D4" />
        <pointLight position={[-5, 4.5, -2]} intensity={2.0} color="#A855F7" />
        <pointLight position={[5, 4.5, -2]} intensity={1.9} color="#F59E0B" />

        <Stars radius={45} depth={35} count={1800} factor={3.2} saturation={0.4} fade speed={0.8} />
        <GalaxyNebulaBackdrop chapterIndex={chapterIndex} />
        <Sparkles count={95} scale={[16, 9, 14]} size={2.4} speed={0.45} color="#38BDF8" />
        <Sparkles count={55} scale={[14, 7, 12]} size={2.0} speed={0.35} color="#C084FC" />
        <Sparkles count={35} scale={[12, 6, 10]} size={1.8} speed={0.3} color="#FCD34D" />

        {/* Reflective Cosmic Floor */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -2]}>
          <planeGeometry args={[48, 48]} />
          <meshStandardMaterial color="#070B22" metalness={0.78} roughness={0.28} />
        </mesh>
        <gridHelper args={[32, 32, '#4C1D95', '#0E1738']} position={[0, 0.01, -2]} />

        <ChapterArchitecture chapterIndex={chapterIndex} />

        {/* 5 Persistent Articulated 3D Characters */}
        <Character3D
          name="An"
          position={[-1.65, 0, 0.5]}
          bodyColor="#E0F2FE"
          accentColor="#38BDF8"
          hairColor="#1E293B"
          speaking={speaker === 'An'}
        />
        <Character3D
          name="AURA"
          position={[1.65, 0, 0.25]}
          bodyColor="#06B6D4"
          accentColor="#35D9F2"
          hairColor="#BAE6FD"
          hologram
          speaking={speaker === 'AURA'}
        />
        {showMinh && (
          <Character3D
            name="Minh"
            position={[0, 0, -1.4]}
            bodyColor="#1E3A8A"
            accentColor="#F59E0B"
            hairColor="#E2E8F0"
            speaking={speaker === 'Minh'}
          />
        )}
        {showKetNoi && (
          <Character3D
            name="Kết Nối"
            position={[0, 0.12, -1.45]}
            bodyColor="#7C3AED"
            accentColor="#C084FC"
            hairColor="#DDD6FE"
            hologram
            speaking={speaker === 'Kết Nối'}
          />
        )}
        {showCita && (
          <Character3D
            name="CITA"
            position={[chapterIndex === 6 ? 3.25 : 0, 0, -1.1]}
            bodyColor="#0F766E"
            accentColor="#34D399"
            hairColor="#CBD5E1"
            speaking={speaker === 'CITA'}
          />
        )}

        <CinematicCamera chapterIndex={chapterIndex} elapsed={elapsed} />
      </Canvas>
    </div>
  );
}
