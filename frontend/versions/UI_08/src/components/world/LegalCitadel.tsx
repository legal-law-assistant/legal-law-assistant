'use client';

import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html, Line } from '@react-three/drei';
import * as THREE from 'three';

interface LegalCitadelProps {
  active: boolean;
  onSelect: () => void;
}

const TREE_POSITIONS: [number, number, number][] = [
  [-8.2, 0, -2.5],
  [8.2, 0, -2.5],
  [-8.2, 0, 4.5],
  [8.2, 0, 4.5],
  [-22.5, 0, 0],
  [22.5, 0, 0],
  [-11, 0, -17.5],
  [11, 0, -17.5],
  [-23, 0, -14.5],
  [23, 0, -14.5],
  [-23, 0, 17.5],
  [23, 0, 17.5],
  [-5.5, 0, -13],
  [5.5, 0, -13],
];

const BOLLARD_POSITIONS: [number, number, number][] = [
  [-6.8, 0, -4.1],
  [6.8, 0, -4.1],
  [-6.8, 0, 5.0],
  [6.8, 0, 5.0],
  [-2.1, 0, -11.5],
  [2.1, 0, -11.5],
  [-11.2, 0, -6.7],
  [11.2, 0, -6.7],
  [-11.2, 0, 8.2],
  [11.2, 0, 8.2],
];

const WALKWAYS: Array<{ from: [number, number]; to: [number, number]; width?: number }> = [
  { from: [0, 0], to: [-15, -9], width: 1.5 },
  { from: [0, 0], to: [15, -9], width: 1.5 },
  { from: [0, 0], to: [15, 11], width: 1.5 },
  { from: [0, 0], to: [-15, 11], width: 1.5 },
  { from: [0, 0], to: [0, -18], width: 1.8 },
  { from: [15, -9], to: [15, 11], width: 1.1 },
  { from: [15, 11], to: [-15, 11], width: 1.1 },
];

const CONDUITS: Array<{ from: [number, number, number]; to: [number, number, number]; color: string }> = [
  { from: [0, 0.35, 0], to: [-15, 0.35, -9], color: '#2563EB' },
  { from: [0, 0.35, 0], to: [15, 0.35, -9], color: '#22D3EE' },
  { from: [0, 0.35, 0], to: [15, 0.35, 11], color: '#38BDF8' },
  { from: [0, 0.35, 0], to: [-15, 0.35, 11], color: '#D4AF37' },
  { from: [0, 0.35, 0], to: [0, 0.35, -18], color: '#22D3EE' },
  { from: [15, 0.45, -9], to: [15, 0.45, 11], color: '#22D3EE' },
  { from: [15, 0.45, 11], to: [-15, 0.45, 11], color: '#D4AF37' },
];

export function LegalCitadel({ active, onSelect }: LegalCitadelProps) {
  const scalesRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const packetRefs = useRef<Array<THREE.Mesh | null>>([]);

  const walkwayMeshes = useMemo(() => {
    return WALKWAYS.map((w) => {
      const dx = w.to[0] - w.from[0];
      const dz = w.to[1] - w.from[1];
      const len = Math.hypot(dx, dz);
      const midX = (w.from[0] + w.to[0]) / 2;
      const midZ = (w.from[1] + w.to[1]) / 2;
      const angle = Math.atan2(dx, dz);
      return { len, midX, midZ, angle, width: w.width || 1.4 };
    });
  }, []);

  const conduitCurves = useMemo(() => {
    return CONDUITS.map((c) => {
      const midX = (c.from[0] + c.to[0]) / 2;
      const midZ = (c.from[2] + c.to[2]) / 2;
      const curve = new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(...c.from),
        new THREE.Vector3(midX, 1.85, midZ),
        new THREE.Vector3(...c.to)
      );
      return {
        color: c.color,
        curve,
        points: curve.getPoints(26).map((p) => [p.x, p.y, p.z] as [number, number, number]),
      };
    });
  }, []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (scalesRef.current) {
      scalesRef.current.rotation.y = t * 0.42;
      scalesRef.current.position.y = 5.55 + Math.sin(t * 2.0) * 0.16;
    }
    if (ringRef.current) {
      ringRef.current.rotation.z = -t * 0.35;
    }
    conduitCurves.forEach((item, i) => {
      const m = packetRefs.current[i];
      if (!m) return;
      const u = (t * 0.24 + i * 0.17) % 1;
      const pos = item.curve.getPointAt(u);
      m.position.copy(pos);
    });
  });

  return (
    <group>
      {/* Campus Ground Plane & Grid Rings */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, 0]} receiveShadow>
        <circleGeometry args={[48, 64]} />
        <meshStandardMaterial color="#07132B" roughness={0.85} metalness={0.2} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.005, 0]}>
        <ringGeometry args={[10.5, 10.78, 64]} />
        <meshBasicMaterial color="#22D3EE" transparent opacity={0.34} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.005, 0]}>
        <ringGeometry args={[21.5, 21.82, 64]} />
        <meshBasicMaterial color="#2563EB" transparent opacity={0.25} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.005, 0]}>
        <ringGeometry args={[32.0, 32.25, 64]} />
        <meshBasicMaterial color="#D4AF37" transparent opacity={0.18} />
      </mesh>

      {/* Architectural Stone Walkways connecting Citadel to 5 Zones */}
      {walkwayMeshes.map((w, idx) => (
        <group key={idx} position={[w.midX, 0.02, w.midZ]} rotation={[0, w.angle, 0]}>
          <mesh receiveShadow>
            <boxGeometry args={[w.width, 0.05, w.len]} />
            <meshStandardMaterial color="#0F2544" roughness={0.6} metalness={0.25} />
          </mesh>
          <mesh position={[-w.width / 2 + 0.06, 0.03, 0]}>
            <boxGeometry args={[0.06, 0.02, w.len]} />
            <meshBasicMaterial color="#22D3EE" transparent opacity={0.55} />
          </mesh>
          <mesh position={[w.width / 2 - 0.06, 0.03, 0]}>
            <boxGeometry args={[0.06, 0.02, w.len]} />
            <meshBasicMaterial color="#22D3EE" transparent opacity={0.55} />
          </mesh>
        </group>
      ))}

      {/* Central Landmark — Legal AI Citadel (Vietnamese Law Symbol) */}
      <group
        position={[0, 0, 0]}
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
        {/* Stepped Plaza Base + Bronze Drum (Trống đồng) Heritage Rings */}
        <mesh position={[0, 0.25, 0]} receiveShadow castShadow>
          <cylinderGeometry args={[6.4, 7.0, 0.5, 36]} />
          <meshStandardMaterial color="#0F2544" roughness={0.45} metalness={0.35} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.52, 0]}>
          <ringGeometry args={[5.35, 5.75, 48]} />
          <meshStandardMaterial color="#D4AF37" metalness={0.85} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.64, 0]} receiveShadow castShadow>
          <cylinderGeometry args={[4.75, 5.2, 0.36, 36]} />
          <meshStandardMaterial color="#E2E8F0" roughness={0.28} metalness={0.15} />
        </mesh>
        <mesh position={[0, 0.87, 0]}>
          <cylinderGeometry args={[4.8, 4.8, 0.08, 36]} />
          <meshStandardMaterial color="#D4AF37" metalness={0.88} roughness={0.22} />
        </mesh>

        {/* Stylized 8-Petal Lotus Base inside Citadel */}
        {Array.from({ length: 8 }).map((_, idx) => {
          const angle = (idx / 8) * Math.PI * 2;
          return (
            <mesh
              key={idx}
              position={[Math.cos(angle) * 1.45, 1.02, Math.sin(angle) * 1.45]}
              rotation={[0.35, -angle, 0]}
            >
              <boxGeometry args={[0.55, 0.14, 0.92]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.25} metalness={0.2} />
            </mesh>
          );
        })}

        {/* 6 Classical-Futuristic Colonnade Pillars */}
        {Array.from({ length: 6 }).map((_, idx) => {
          const angle = (idx / 6) * Math.PI * 2;
          const x = Math.cos(angle) * 3.55;
          const z = Math.sin(angle) * 3.55;
          return (
            <group key={idx} position={[x, 2.28, z]}>
              <mesh castShadow>
                <cylinderGeometry args={[0.24, 0.3, 2.8, 14]} />
                <meshStandardMaterial color="#F8FAFC" roughness={0.25} metalness={0.2} />
              </mesh>
              <mesh position={[0, 1.48, 0]}>
                <cylinderGeometry args={[0.34, 0.26, 0.18, 14]} />
                <meshStandardMaterial color="#D4AF37" metalness={0.82} roughness={0.28} />
              </mesh>
            </group>
          );
        })}

        {/* Upper Dome & Glowing AI Core */}
        <mesh position={[0, 3.85, 0]} castShadow>
          <cylinderGeometry args={[3.95, 4.15, 0.32, 36]} />
          <meshStandardMaterial color="#0F2544" roughness={0.3} metalness={0.5} />
        </mesh>
        <mesh position={[0, 4.04, 0]}>
          <cylinderGeometry args={[2.9, 3.5, 0.24, 36]} />
          <meshStandardMaterial color="#1E3A8A" roughness={0.28} metalness={0.45} />
        </mesh>
        <mesh position={[0, 2.25, 0]}>
          <cylinderGeometry args={[1.18, 1.18, 2.5, 24]} />
          <meshStandardMaterial
            color="#22D3EE"
            emissive="#22D3EE"
            emissiveIntensity={active ? 1.15 : 0.7}
            transparent
            opacity={0.35}
          />
        </mesh>
        <mesh ref={ringRef} rotation={[Math.PI / 2, 0, 0]} position={[0, 4.2, 0]}>
          <torusGeometry args={[2.55, 0.08, 12, 48]} />
          <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={0.85} />
        </mesh>

        {/* Floating Bronze-Gold Scales of Justice */}
        <group ref={scalesRef} position={[0, 5.55, 0]}>
          <mesh>
            <cylinderGeometry args={[0.09, 0.14, 1.9, 12]} />
            <meshStandardMaterial color="#D4AF37" metalness={0.88} roughness={0.22} />
          </mesh>
          <mesh position={[0, 0.68, 0]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.06, 0.06, 2.35, 12]} />
            <meshStandardMaterial color="#D4AF37" metalness={0.88} roughness={0.22} />
          </mesh>
          <mesh position={[-1.08, 0.05, 0]}>
            <coneGeometry args={[0.44, 0.22, 18]} />
            <meshStandardMaterial color="#D4AF37" metalness={0.88} roughness={0.22} />
          </mesh>
          <mesh position={[1.08, 0.05, 0]}>
            <coneGeometry args={[0.44, 0.22, 18]} />
            <meshStandardMaterial color="#D4AF37" metalness={0.88} roughness={0.22} />
          </mesh>
          {/* Top Star Beacon */}
          <mesh position={[0, 1.08, 0]}>
            <octahedronGeometry args={[0.24, 0]} />
            <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={1.5} />
          </mesh>
        </group>

        <Html position={[0, 7.35, 0]} center distanceFactor={34}>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelect();
            }}
            className={`px-3.5 py-1.5 rounded-full border backdrop-blur-md transition whitespace-nowrap flex items-center gap-2 ${
              active
                ? 'bg-[#0A1D42]/95 border-[#D4AF37] text-white shadow-goldGlow'
                : 'bg-[#06122B]/85 border-[#22D3EE]/45 text-slate-100 hover:border-[#D4AF37]'
            }`}
          >
            <span className="w-2 h-2 rounded-full bg-[#D4AF37]" />
            <span className="text-left leading-tight">
              <span className="block text-[9px] font-bold tracking-wider text-[#F3E5AB]">
                PHÁP LUẬT VIỆT NAM
              </span>
              <span className="block text-[11px] font-bold">LEGAL AI CITADEL · TRUNG TÂM</span>
            </span>
          </button>
        </Html>
      </group>

      {/* Illuminated Campus Light Bollards */}
      {BOLLARD_POSITIONS.map((pos, idx) => (
        <group key={idx} position={pos}>
          <mesh position={[0, 0.4, 0]} castShadow>
            <cylinderGeometry args={[0.1, 0.13, 0.8, 8]} />
            <meshStandardMaterial color="#0F2544" metalness={0.6} roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.86, 0]}>
            <sphereGeometry args={[0.12, 10, 10]} />
            <meshStandardMaterial color="#22D3EE" emissive="#22D3EE" emissiveIntensity={1.2} />
          </mesh>
        </group>
      ))}

      {/* Glowing Conduits & Flowing Data Packets */}
      {conduitCurves.map((c, idx) => (
        <group key={idx}>
          <Line points={c.points} color={c.color} lineWidth={1.6} transparent opacity={0.48} />
          <mesh
            ref={(el) => {
              packetRefs.current[idx] = el;
            }}
          >
            <sphereGeometry args={[0.18, 10, 10]} />
            <meshBasicMaterial color={c.color} />
          </mesh>
        </group>
      ))}

      {/* Stylized Campus Trees */}
      {TREE_POSITIONS.map((pos, idx) => (
        <group key={idx} position={pos}>
          <mesh position={[0, 0.65, 0]} castShadow>
            <cylinderGeometry args={[0.14, 0.2, 1.3, 8]} />
            <meshStandardMaterial color="#475569" roughness={0.85} />
          </mesh>
          <mesh position={[0, 1.75, 0]} castShadow>
            <coneGeometry args={[0.92, 1.9, 8]} />
            <meshStandardMaterial color="#0D9488" roughness={0.65} />
          </mesh>
          <mesh position={[0, 2.55, 0]} castShadow>
            <coneGeometry args={[0.64, 1.3, 8]} />
            <meshStandardMaterial color="#14B8A6" roughness={0.65} />
          </mesh>
        </group>
      ))}
    </group>
  );
}
