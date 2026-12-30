'use client';

import { useMemo, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import { Float, Html, Line } from '@react-three/drei';
import * as THREE from 'three';
import {
  AGENT_FEATURED_SCENARIO,
  LEGAL_DOMAINS,
  ZONES,
  type LegalDomainItem,
  type VideoId,
  type ZoneId,
} from '../../data/worldData';
import type { CitationStatus } from '../../types/legal';

interface Zones3DProps {
  activeZone: ZoneId;
  selectedDomainId: string;
  validatorStatus: CitationStatus;
  onSelectZone: (zoneId: ZoneId) => void;
  onSelectDomain: (domainId: string, worldPos: [number, number, number]) => void;
  onOpenVideo: (videoId: VideoId) => void;
}

function DomainEmblemMesh({ domain }: { domain: LegalDomainItem }) {
  switch (domain.emblemType) {
    case 'worker':
      return (
        <group>
          <mesh position={[0, 0.3, 0]} castShadow>
            <boxGeometry args={[0.72, 0.5, 0.24]} />
            <meshStandardMaterial color={domain.color} roughness={0.35} metalness={0.3} />
          </mesh>
          <mesh position={[0, 0.62, 0]}>
            <torusGeometry args={[0.16, 0.04, 8, 16, Math.PI]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.8} roughness={0.25} />
          </mesh>
        </group>
      );
    case 'house_land':
      return (
        <group>
          <mesh position={[0, 0.24, 0]} castShadow>
            <boxGeometry args={[0.64, 0.42, 0.58]} />
            <meshStandardMaterial color="#F8FAFC" roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.62, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
            <coneGeometry args={[0.52, 0.38, 4]} />
            <meshStandardMaterial color={domain.color} roughness={0.4} />
          </mesh>
        </group>
      );
    case 'family':
      return (
        <group>
          <mesh position={[-0.14, 0.36, 0]} castShadow>
            <torusGeometry args={[0.22, 0.06, 10, 24]} />
            <meshStandardMaterial color={domain.color} metalness={0.5} roughness={0.25} />
          </mesh>
          <mesh position={[0.14, 0.36, 0.08]} castShadow>
            <torusGeometry args={[0.22, 0.06, 10, 24]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.7} roughness={0.25} />
          </mesh>
        </group>
      );
    case 'inheritance':
      return (
        <group rotation={[0, 0, 0.22]}>
          <mesh position={[0, 0.38, 0]} castShadow>
            <cylinderGeometry args={[0.16, 0.16, 0.72, 16]} />
            <meshStandardMaterial color="#F4DDA8" roughness={0.4} />
          </mesh>
          <mesh position={[0, 0.38, 0]}>
            <torusGeometry args={[0.18, 0.04, 8, 20]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.8} roughness={0.2} />
          </mesh>
        </group>
      );
    case 'traffic_light':
      return (
        <group>
          <mesh position={[0, 0.44, 0]} castShadow>
            <boxGeometry args={[0.3, 0.74, 0.24]} />
            <meshStandardMaterial color="#0F172A" roughness={0.4} metalness={0.5} />
          </mesh>
          <mesh position={[0, 0.65, 0.13]}>
            <sphereGeometry args={[0.075, 12, 12]} />
            <meshStandardMaterial color="#EF4444" emissive="#EF4444" emissiveIntensity={1.2} />
          </mesh>
          <mesh position={[0, 0.44, 0.13]}>
            <sphereGeometry args={[0.075, 12, 12]} />
            <meshStandardMaterial color="#F59E0B" emissive="#F59E0B" emissiveIntensity={1.2} />
          </mesh>
          <mesh position={[0, 0.23, 0.13]}>
            <sphereGeometry args={[0.075, 12, 12]} />
            <meshStandardMaterial color="#22C55E" emissive="#22C55E" emissiveIntensity={1.2} />
          </mesh>
        </group>
      );
    case 'contract_pen':
      return (
        <group>
          <mesh position={[-0.06, 0.36, 0]} rotation={[0.15, 0, 0.1]} castShadow>
            <boxGeometry args={[0.5, 0.64, 0.06]} />
            <meshStandardMaterial color="#F8FAFC" roughness={0.3} />
          </mesh>
          <mesh position={[0.22, 0.44, 0.1]} rotation={[0, 0, -0.45]} castShadow>
            <cylinderGeometry args={[0.04, 0.015, 0.65, 10]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.8} roughness={0.2} />
          </mesh>
        </group>
      );
    case 'business_office':
      return (
        <group>
          <mesh position={[-0.16, 0.42, 0]} castShadow>
            <boxGeometry args={[0.26, 0.74, 0.26]} />
            <meshStandardMaterial color={domain.color} roughness={0.3} metalness={0.45} />
          </mesh>
          <mesh position={[0.16, 0.3, 0.06]} castShadow>
            <boxGeometry args={[0.24, 0.5, 0.24]} />
            <meshStandardMaterial color="#38BDF8" roughness={0.3} metalness={0.45} />
          </mesh>
        </group>
      );
    case 'education_cap':
      return (
        <group>
          {/* Cap base */}
          <mesh position={[0, 0.24, 0]} castShadow>
            <cylinderGeometry args={[0.28, 0.32, 0.22, 18]} />
            <meshStandardMaterial color="#1E3A8A" roughness={0.35} metalness={0.3} />
          </mesh>
          {/* Mortarboard diamond top */}
          <mesh position={[0, 0.42, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
            <boxGeometry args={[0.76, 0.07, 0.76]} />
            <meshStandardMaterial color={domain.color} roughness={0.28} metalness={0.4} />
          </mesh>
          {/* Gold button & hanging tassel */}
          <mesh position={[0, 0.48, 0]}>
            <sphereGeometry args={[0.055, 10, 10]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.85} roughness={0.2} />
          </mesh>
          <mesh position={[0.32, 0.28, 0]} rotation={[0, 0, -0.15]}>
            <cylinderGeometry args={[0.025, 0.04, 0.34, 8]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.75} roughness={0.25} />
          </mesh>
        </group>
      );
    case 'admin_docs':
      return (
        <group>
          <mesh position={[0, 0.2, 0]} castShadow>
            <cylinderGeometry args={[0.28, 0.32, 0.12, 18]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.75} roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.46, 0]} castShadow>
            <cylinderGeometry args={[0.11, 0.14, 0.44, 14]} />
            <meshStandardMaterial color={domain.color} roughness={0.3} />
          </mesh>
        </group>
      );
    case 'justice_gavel':
      return (
        <group rotation={[0, 0, -0.35]}>
          <mesh position={[0, 0.45, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.13, 0.13, 0.54, 14]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.75} roughness={0.25} />
          </mesh>
          <mesh position={[0, 0.16, 0]} castShadow>
            <cylinderGeometry args={[0.045, 0.055, 0.58, 10]} />
            <meshStandardMaterial color="#94A3B8" metalness={0.5} />
          </mesh>
        </group>
      );
    case 'tax_calc':
      return (
        <group>
          <mesh position={[0, 0.38, 0]} castShadow>
            <boxGeometry args={[0.52, 0.62, 0.16]} />
            <meshStandardMaterial color="#4C1D95" roughness={0.35} />
          </mesh>
          <mesh position={[0, 0.54, 0.09]}>
            <boxGeometry args={[0.38, 0.15, 0.03]} />
            <meshStandardMaterial color="#35D9F2" emissive="#35D9F2" emissiveIntensity={0.9} />
          </mesh>
        </group>
      );
    case 'insurance_umbrella':
    default:
      return (
        <group>
          <mesh position={[0, 0.52, 0]} castShadow>
            <coneGeometry args={[0.42, 0.28, 12]} />
            <meshStandardMaterial color={domain.color} roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.24, 0]}>
            <cylinderGeometry args={[0.035, 0.035, 0.52, 8]} />
            <meshStandardMaterial color="#F8FAFC" />
          </mesh>
        </group>
      );
  }
}

function ZoneLabel({
  position,
  code,
  title,
  color,
  active,
  onClick,
}: {
  position: [number, number, number];
  code: string;
  title: string;
  color: string;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <Html position={position} center distanceFactor={34}>
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onClick();
        }}
        className={`px-3 py-1.5 rounded-full border backdrop-blur-md transition whitespace-nowrap flex items-center gap-2 ${
          active
            ? 'bg-[#160E33]/95 border-[#35D9F2] text-white shadow-cyanGlow'
            : 'bg-[#100C2A]/85 border-blue-400/40 text-slate-100 hover:border-[#35D9F2]'
        }`}
      >
        <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: color }} />
        <span className="text-left leading-tight">
          <span className="block text-[9px] font-bold tracking-wider text-[#35D9F2]">{code}</span>
          <span className="block text-[11px] font-bold">{title}</span>
        </span>
      </button>
    </Html>
  );
}

export function Zones3D({
  activeZone,
  selectedDomainId,
  validatorStatus,
  onSelectZone,
  onSelectDomain,
  onOpenVideo,
}: Zones3DProps) {
  const [hoveredDomain, setHoveredDomain] = useState<string | null>(null);

  const ragCubeRef = useRef<THREE.Mesh>(null);
  const agentCoreRef = useRef<THREE.Mesh>(null);
  const agentRing1Ref = useRef<THREE.Mesh>(null);
  const agentRing2Ref = useRef<THREE.Mesh>(null);
  const agentPulseRefs = useRef<Array<THREE.Mesh | null>>([]);
  const shieldRef = useRef<THREE.Mesh>(null);
  const scannerRef = useRef<THREE.Mesh>(null);
  const arenaPillarsRef = useRef<THREE.Group>(null);
  const [hoveredBranch, setHoveredBranch] = useState<string | null>(null);

  const domainPositions = useMemo(() => {
    const base = ZONES.discovery.position;
    return LEGAL_DOMAINS.map((dom, idx) => {
      const angle = (idx / LEGAL_DOMAINS.length) * Math.PI * 2 - Math.PI / 2;
      const radius = 4.65;
      const lx = Math.cos(angle) * radius;
      const lz = Math.sin(angle) * radius;
      return {
        domain: dom,
        local: [lx, 0, lz] as [number, number, number],
        world: [base[0] + lx, 0, base[2] + lz] as [number, number, number],
      };
    });
  }, []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (ragCubeRef.current) {
      ragCubeRef.current.rotation.y = t * 0.7;
      ragCubeRef.current.rotation.x = Math.sin(t * 0.6) * 0.25;
      ragCubeRef.current.position.y = 3.15 + Math.sin(t * 2.1) * 0.16;
    }
    if (agentCoreRef.current) {
      agentCoreRef.current.rotation.y = -t * 0.85;
      agentCoreRef.current.position.y = 2.6 + Math.sin(t * 2.4) * 0.14;
    }
    if (agentRing1Ref.current && agentRing2Ref.current) {
      agentRing1Ref.current.rotation.z = t * 0.9;
      agentRing2Ref.current.rotation.x = -t * 0.75;
    }
    AGENT_FEATURED_SCENARIO.branches.forEach((_, idx) => {
      const m = agentPulseRefs.current[idx];
      if (!m) return;
      const angle = (idx / 4) * Math.PI * 2 + Math.PI / 4;
      const bx = Math.cos(angle) * 3.55;
      const bz = Math.sin(angle) * 3.55;
      const u = (t * 0.55 + idx * 0.25) % 1;
      m.position.set(bx * u, THREE.MathUtils.lerp(2.6, 1.55, u), bz * u);
    });
    if (shieldRef.current) {
      shieldRef.current.rotation.y = Math.sin(t * 1.1) * 0.35;
      shieldRef.current.position.y = 2.75 + Math.sin(t * 2.0) * 0.12;
    }
    if (scannerRef.current) {
      scannerRef.current.position.y = 1.6 + ((t * 1.2) % 2.1);
    }
    if (arenaPillarsRef.current) {
      arenaPillarsRef.current.rotation.y = t * 0.22;
    }
  });

  const validatorBeaconColor =
    validatorStatus === 'PASS' ? '#10B981' : validatorStatus === 'FAIL' ? '#EF4444' : '#F59E0B';

  return (
    <group>
      {/* =================================================================== */}
      {/* ZONE 01 — LEGAL DISCOVERY (11 Legal Domain Pedestals)               */}
      {/* =================================================================== */}
      <group
        position={ZONES.discovery.position}
        onClick={(e) => {
          e.stopPropagation();
          onSelectZone('discovery');
        }}
      >
        <mesh position={[0, 0.14, 0]} receiveShadow>
          <cylinderGeometry args={[6.1, 6.4, 0.28, 36]} />
          <meshStandardMaterial color="#160E33" roughness={0.45} metalness={0.3} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.3, 0]}>
          <ringGeometry args={[4.4, 4.9, 48]} />
          <meshBasicMaterial color="#8B5CF6" transparent opacity={0.45} />
        </mesh>

        {/* Central Discovery Monument */}
        <mesh position={[0, 0.95, 0]} castShadow>
          <cylinderGeometry args={[0.9, 1.2, 1.5, 16]} />
          <meshStandardMaterial color="#21123F" metalness={0.4} roughness={0.35} />
        </mesh>
        <Float speed={2.2} floatIntensity={0.35}>
          <mesh position={[0, 2.35, 0]}>
            <icosahedronGeometry args={[0.62, 0]} />
            <meshStandardMaterial color="#35D9F2" emissive="#35D9F2" emissiveIntensity={0.85} wireframe />
          </mesh>
        </Float>

        {/* 11 Interactive Legal Domain Pedestals */}
        {domainPositions.map(({ domain, local, world }) => {
          const isSelected = activeZone === 'discovery' && selectedDomainId === domain.id;
          const isHovered = hoveredDomain === domain.id;
          return (
            <group key={domain.id}>
              <Line
                points={[
                  [0, 0.75, 0],
                  [local[0], 0.55, local[2]],
                ]}
                color={isSelected ? '#35D9F2' : '#8B5CF6'}
                lineWidth={isSelected ? 1.8 : 0.9}
                transparent
                opacity={isSelected ? 0.85 : 0.3}
              />
              <group
                position={local}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectDomain(domain.id, world);
                }}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  setHoveredDomain(domain.id);
                  document.body.style.cursor = 'pointer';
                }}
                onPointerOut={() => {
                  setHoveredDomain(null);
                  document.body.style.cursor = 'auto';
                }}
              >
                <mesh position={[0, 0.42, 0]} castShadow receiveShadow>
                  <cylinderGeometry args={[0.56, 0.68, 0.56, 16]} />
                  <meshStandardMaterial
                    color={isSelected ? '#6366F1' : '#21123F'}
                    emissive={isSelected || isHovered ? domain.color : '#000000'}
                    emissiveIntensity={isSelected ? 0.55 : isHovered ? 0.3 : 0}
                    roughness={0.35}
                  />
                </mesh>
                <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.72, 0]}>
                  <ringGeometry args={[0.48, 0.57, 24]} />
                  <meshBasicMaterial color={domain.color} transparent opacity={isSelected ? 1 : 0.6} />
                </mesh>
                {isSelected && (
                  <mesh position={[0, 1.5, 0]}>
                    <cylinderGeometry args={[0.04, 0.48, 1.6, 16, 1, true]} />
                    <meshBasicMaterial color="#35D9F2" transparent opacity={0.18} side={THREE.DoubleSide} />
                  </mesh>
                )}
                <group position={[0, 0.72, 0]} scale={isSelected || isHovered ? 1.12 : 1}>
                  <DomainEmblemMesh domain={domain} />
                </group>
                {(isSelected || isHovered) && (
                  <Html position={[0, 1.85, 0]} center distanceFactor={24}>
                    <div className="px-2.5 py-1 rounded-lg bg-[#100C2A]/95 border border-[#35D9F2]/70 text-[10px] font-bold text-white whitespace-nowrap shadow-cyanGlow">
                      {domain.name}
                    </div>
                  </Html>
                )}
              </group>
            </group>
          );
        })}

        {/* Clickable Video 01 Screen at Legal Discovery */}
        <group
          position={[0, 1.4, -5.9]}
          onClick={(e) => {
            e.stopPropagation();
            onOpenVideo('video-01');
          }}
        >
          <mesh castShadow>
            <boxGeometry args={[2.9, 1.5, 0.14]} />
            <meshStandardMaterial color="#100C2A" emissive="#8B5CF6" emissiveIntensity={0.45} />
          </mesh>
          <Html position={[0, 0, 0.12]} center distanceFactor={26}>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenVideo('video-01');
              }}
              className="px-2.5 py-1 rounded-lg bg-[#080B1E]/90 border border-[#35D9F2]/60 text-[10px] font-bold text-[#35D9F2] hover:bg-[#8B5CF6]/40 whitespace-nowrap"
            >
              ▶ VIDEO 01 · Giới thiệu
            </button>
          </Html>
        </group>

        <ZoneLabel
          position={[0, 4.1, 0]}
          code={ZONES.discovery.code}
          title={ZONES.discovery.name}
          color={ZONES.discovery.color}
          active={activeZone === 'discovery'}
          onClick={() => onSelectZone('discovery')}
        />
      </group>

      {/* =================================================================== */}
      {/* ZONE 02 — RAG LIBRARY (Bookshelves, Floating Legal Docs & Qdrant)   */}
      {/* =================================================================== */}
      <group
        position={ZONES.rag.position}
        onClick={(e) => {
          e.stopPropagation();
          onSelectZone('rag');
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={() => {
          document.body.style.cursor = 'auto';
        }}
      >
        <mesh position={[0, 0.16, 0]} receiveShadow>
          <boxGeometry args={[9.2, 0.32, 7.6]} />
          <meshStandardMaterial color="#160E33" roughness={0.4} metalness={0.35} />
        </mesh>

        {/* Glass Library Roof & Twin Bookshelf Towers */}
        {[-2.8, 2.8].map((x, idx) => (
          <group key={idx} position={[x, 1.8, -0.5]}>
            <mesh castShadow>
              <boxGeometry args={[1.6, 3.0, 3.8]} />
              <meshStandardMaterial color="#21123F" roughness={0.3} metalness={0.4} />
            </mesh>
            {[0.6, 1.4, 2.2].map((y, row) => (
              <mesh key={row} position={[0, y - 1.4, 1.95]}>
                <boxGeometry args={[1.3, 0.22, 0.08]} />
                <meshStandardMaterial color="#35D9F2" emissive="#35D9F2" emissiveIntensity={0.85} />
              </mesh>
            ))}
          </group>
        ))}

        {/* Holographic Qdrant Vector Cube */}
        <mesh ref={ragCubeRef} position={[0, 3.15, 0.2]} castShadow>
          <boxGeometry args={[1.45, 1.45, 1.45]} />
          <meshStandardMaterial
            color="#35D9F2"
            emissive="#0891B2"
            emissiveIntensity={0.9}
            transparent
            opacity={0.78}
            roughness={0.15}
          />
        </mesh>

        {/* Floating Legal Document Slabs */}
        {[-1.3, 0, 1.3].map((x, i) => (
          <Float key={i} speed={2 + i * 0.4} floatIntensity={0.35}>
            <mesh position={[x, 1.55 + (i % 2) * 0.35, 1.8]} rotation={[0.1, (i - 1) * 0.2, 0]}>
              <boxGeometry args={[0.75, 1.0, 0.08]} />
              <meshStandardMaterial color="#F8FAFC" emissive="#A78BFA" emissiveIntensity={0.28} />
            </mesh>
          </Float>
        ))}

        {/* Clickable Video 02 Screen + Hologram Pipeline */}
        <group
          position={[0, 1.45, -2.5]}
          onClick={(e) => {
            e.stopPropagation();
            onOpenVideo('video-02');
          }}
        >
          <mesh>
            <boxGeometry args={[3.4, 1.8, 0.16]} />
            <meshStandardMaterial color="#100C2A" emissive="#0EA5E9" emissiveIntensity={0.5} />
          </mesh>
          <Html position={[0, 0, 0.14]} center distanceFactor={26}>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenVideo('video-02');
              }}
              className="px-2.5 py-1 rounded-lg bg-[#080B1E]/90 border border-[#35D9F2]/70 text-[10px] font-bold text-[#35D9F2] hover:bg-cyan-500/25 whitespace-nowrap"
            >
              ▶ VIDEO 02 · RAG Retrieval
            </button>
          </Html>
        </group>

        {activeZone === 'rag' && (
          <Html position={[0, 4.55, 0.2]} center distanceFactor={28}>
            <div className="px-3 py-1.5 rounded-xl bg-[#080B1E]/95 border border-[#35D9F2]/60 text-[10px] font-semibold text-cyan-100 whitespace-nowrap shadow-cyanGlow">
              Question → Query → Embedding → Supabase Vector/FTS → Legal Chunks
            </div>
          </Html>
        )}

        <ZoneLabel
          position={[0, 5.45, 0]}
          code={ZONES.rag.code}
          title={ZONES.rag.name}
          color={ZONES.rag.color}
          active={activeZone === 'rag'}
          onClick={() => onSelectZone('rag')}
        />
      </group>

      {/* =================================================================== */}
      {/* ZONE 03 — AI AGENT CENTER (Neural Core + 4 Connected Branch Nodes)  */}
      {/* =================================================================== */}
      <group
        position={ZONES.agent.position}
        onClick={(e) => {
          e.stopPropagation();
          onSelectZone('agent');
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={() => {
          document.body.style.cursor = 'auto';
        }}
      >
        <mesh position={[0, 0.16, 0]} receiveShadow>
          <cylinderGeometry args={[5.4, 5.8, 0.32, 32]} />
          <meshStandardMaterial color="#160E33" roughness={0.4} metalness={0.4} />
        </mesh>

        {/* Central Neural Core */}
        <mesh ref={agentCoreRef} position={[0, 2.6, 0]}>
          <octahedronGeometry args={[1.05, 0]} />
          <meshStandardMaterial color="#38BDF8" emissive="#35D9F2" emissiveIntensity={1.15} roughness={0.15} />
        </mesh>
        <mesh ref={agentRing1Ref} position={[0, 2.6, 0]} rotation={[Math.PI / 3, 0, 0]}>
          <torusGeometry args={[1.85, 0.06, 12, 42]} />
          <meshStandardMaterial color="#35D9F2" emissive="#35D9F2" emissiveIntensity={0.85} />
        </mesh>
        <mesh ref={agentRing2Ref} position={[0, 2.6, 0]} rotation={[-Math.PI / 3, Math.PI / 4, 0]}>
          <torusGeometry args={[2.25, 0.05, 12, 42]} />
          <meshStandardMaterial color="#D6B36A" emissive="#D6B36A" emissiveIntensity={0.65} />
        </mesh>

        {/* 4 Connected Analysis Branch Nodes */}
        {AGENT_FEATURED_SCENARIO.branches.map((br, idx) => {
          const angle = (idx / 4) * Math.PI * 2 + Math.PI / 4;
          const bx = Math.cos(angle) * 3.55;
          const bz = Math.sin(angle) * 3.55;
          const isNodeHovered = hoveredBranch === br.id;
          return (
            <group key={br.id}>
              <Line
                points={[
                  [0, 2.6, 0],
                  [bx, 1.55, bz],
                ]}
                color={br.color}
                lineWidth={1.8}
              />
              <mesh
                ref={(el) => {
                  agentPulseRefs.current[idx] = el;
                }}
              >
                <sphereGeometry args={[0.14, 10, 10]} />
                <meshBasicMaterial color={br.color} />
              </mesh>
              <mesh position={[bx, 0.72, bz]} castShadow>
                <cylinderGeometry args={[0.38, 0.48, 1.1, 12]} />
                <meshStandardMaterial color="#21123F" metalness={0.4} />
              </mesh>
              <mesh
                position={[bx, 1.55, bz]}
                onPointerOver={(e) => {
                  e.stopPropagation();
                  setHoveredBranch(br.id);
                  document.body.style.cursor = 'pointer';
                }}
                onPointerOut={() => {
                  setHoveredBranch(null);
                  document.body.style.cursor = 'auto';
                }}
              >
                <sphereGeometry args={[0.36, 16, 16]} />
                <meshStandardMaterial color={br.color} emissive={br.color} emissiveIntensity={0.85} />
              </mesh>
              {(activeZone === 'agent' || isNodeHovered) && (
                <Html position={[bx, 2.35, bz]} center distanceFactor={25}>
                  <div className="px-2 py-1 rounded-lg bg-[#100C2A]/95 border border-cyan-400/50 text-[10px] font-bold text-white whitespace-nowrap shadow-cyanGlow">
                    {idx + 1}. {br.title}
                  </div>
                </Html>
              )}
            </group>
          );
        })}

        {/* Clickable Video 03 Screen */}
        <group
          position={[0, 1.3, -4.2]}
          onClick={(e) => {
            e.stopPropagation();
            onOpenVideo('video-03');
          }}
        >
          <mesh>
            <boxGeometry args={[2.8, 1.45, 0.14]} />
            <meshStandardMaterial color="#100C2A" emissive="#38BDF8" emissiveIntensity={0.45} />
          </mesh>
          <Html position={[0, 0, 0.12]} center distanceFactor={26}>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenVideo('video-03');
              }}
              className="px-2.5 py-1 rounded-lg bg-[#080B1E]/90 border border-[#38BDF8]/70 text-[10px] font-bold text-[#38BDF8] hover:bg-blue-500/25 whitespace-nowrap"
            >
              ▶ VIDEO 03 · AI Agent
            </button>
          </Html>
        </group>

        <ZoneLabel
          position={[0, 5.1, 0]}
          code={ZONES.agent.code}
          title={ZONES.agent.name}
          color={ZONES.agent.color}
          active={activeZone === 'agent'}
          onClick={() => onSelectZone('agent')}
        />
      </group>

      {/* =================================================================== */}
      {/* ZONE 04 — CITATION VALIDATOR (Shield, Screens, Scanner & Beacon)    */}
      {/* =================================================================== */}
      <group
        position={ZONES.validator.position}
        onClick={(e) => {
          e.stopPropagation();
          onSelectZone('validator');
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={() => {
          document.body.style.cursor = 'auto';
        }}
      >
        <mesh position={[0, 0.16, 0]} receiveShadow>
          <cylinderGeometry args={[5.4, 5.8, 0.32, 8]} />
          <meshStandardMaterial color="#160E33" roughness={0.4} metalness={0.45} />
        </mesh>

        {/* Dual Holographic Comparison Screens (Claim vs Evidence) */}
        <mesh position={[-2.15, 1.9, -0.4]} rotation={[0, 0.38, 0]}>
          <boxGeometry args={[2.1, 2.3, 0.12]} />
          <meshStandardMaterial color="#21123F" emissive="#8B5CF6" emissiveIntensity={0.48} />
        </mesh>
        <mesh position={[2.15, 1.9, -0.4]} rotation={[0, -0.38, 0]}>
          <boxGeometry args={[2.1, 2.3, 0.12]} />
          <meshStandardMaterial color="#21123F" emissive="#D6B36A" emissiveIntensity={0.42} />
        </mesh>

        {/* Comparison Data Flows from Screens to Protective Shield */}
        <Line
          points={[
            [-1.35, 2.25, -0.1],
            [0, 2.75, 0.3],
            [1.35, 2.25, -0.1],
          ]}
          color="#35D9F2"
          lineWidth={2}
        />

        {/* Legal Document Stack Models in Validator */}
        {[-1.5, 1.5].map((x, idx) => (
          <group key={idx} position={[x, 0.65, 2.0]}>
            <mesh position={[0, 0, 0]} castShadow>
              <boxGeometry args={[0.9, 0.16, 1.15]} />
              <meshStandardMaterial color="#F8FAFC" roughness={0.3} />
            </mesh>
            <mesh position={[0.04, 0.17, -0.02]} rotation={[0, 0.08, 0]} castShadow>
              <boxGeometry args={[0.88, 0.14, 1.12]} />
              <meshStandardMaterial color="#E2E8F0" roughness={0.3} />
            </mesh>
          </group>
        ))}

        {/* Central Protective Gold Shield */}
        <mesh ref={shieldRef} position={[0, 2.75, 0.3]} castShadow>
          <cylinderGeometry args={[1.15, 0.65, 1.95, 6]} />
          <meshStandardMaterial color="#D6B36A" metalness={0.85} roughness={0.22} />
        </mesh>

        {/* Scanning Plane */}
        <mesh ref={scannerRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 2.0, 0.3]}>
          <ringGeometry args={[1.25, 1.45, 32]} />
          <meshBasicMaterial color="#35D9F2" transparent opacity={0.78} side={THREE.DoubleSide} />
        </mesh>

        {/* Live Status Beacon */}
        <mesh position={[0, 4.35, 0]}>
          <sphereGeometry args={[0.36, 16, 16]} />
          <meshStandardMaterial
            color={validatorBeaconColor}
            emissive={validatorBeaconColor}
            emissiveIntensity={1.4}
          />
        </mesh>

        {/* Clickable Video 04 Screen */}
        <group
          position={[0, 1.3, -3.5]}
          onClick={(e) => {
            e.stopPropagation();
            onOpenVideo('video-04');
          }}
        >
          <mesh>
            <boxGeometry args={[2.7, 1.4, 0.14]} />
            <meshStandardMaterial color="#100C2A" emissive="#D6B36A" emissiveIntensity={0.42} />
          </mesh>
          <Html position={[0, 0, 0.12]} center distanceFactor={26}>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenVideo('video-04');
              }}
              className="px-2.5 py-1 rounded-lg bg-[#080B1E]/90 border border-[#D6B36A]/70 text-[10px] font-bold text-[#F4DDA8] hover:bg-amber-500/20 whitespace-nowrap"
            >
              ▶ VIDEO 04 · Validator
            </button>
          </Html>
        </group>

        <ZoneLabel
          position={[0, 5.2, 0]}
          code={ZONES.validator.code}
          title={ZONES.validator.name}
          color={ZONES.validator.color}
          active={activeZone === 'validator'}
          onClick={() => onSelectZone('validator')}
        />
      </group>

      {/* =================================================================== */}
      {/* ZONE 05 — DEMO ARENA (Grand Amphitheater + Big Stage Screen)        */}
      {/* =================================================================== */}
      <group
        position={ZONES.arena.position}
        onClick={(e) => {
          e.stopPropagation();
          onSelectZone('arena');
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={() => {
          document.body.style.cursor = 'auto';
        }}
      >
        <mesh position={[0, 0.2, 0]} receiveShadow>
          <cylinderGeometry args={[6.4, 6.9, 0.4, 40]} />
          <meshStandardMaterial color="#21123F" roughness={0.35} metalness={0.4} />
        </mesh>
        <mesh position={[0, 0.48, 0]} receiveShadow>
          <cylinderGeometry args={[4.6, 5.0, 0.24, 40]} />
          <meshStandardMaterial color="#4C1D95" roughness={0.35} />
        </mesh>

        {/* Grand Presentation Screen */}
        <group position={[0, 2.95, -2.5]}>
          <mesh castShadow>
            <boxGeometry args={[6.8, 3.6, 0.28]} />
            <meshStandardMaterial color="#100C2A" metalness={0.65} roughness={0.3} />
          </mesh>
          <mesh
            position={[0, 0, 0.16]}
            onClick={(e) => {
              e.stopPropagation();
              onOpenVideo('video-05');
            }}
          >
            <planeGeometry args={[6.3, 3.15]} />
            <meshStandardMaterial color="#0EA5E9" emissive="#8B5CF6" emissiveIntensity={0.65} />
          </mesh>
          <Html position={[0, 0, 0.22]} center distanceFactor={28}>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onOpenVideo('video-05');
              }}
              className="px-4 py-2 rounded-xl bg-[#080B1E]/90 border border-[#35D9F2]/75 text-center whitespace-nowrap shadow-cyanGlow hover:bg-[#160E33] transition"
            >
              <span className="block text-[9px] font-bold uppercase tracking-widest text-[#D6B36A]">
                SÂN KHẤU TRÌNH DIỄN HỆ THỐNG
              </span>
              <span className="block text-xs font-extrabold text-white mt-0.5">
                ▶ VIDEO 05 · FULL SYSTEM DEMO
              </span>
            </button>
          </Html>
          <mesh position={[0, 1.95, 0]}>
            <boxGeometry args={[7.0, 0.14, 0.34]} />
            <meshStandardMaterial color="#D6B36A" metalness={0.85} roughness={0.25} />
          </mesh>
        </group>

        {/* Orbiting RAG · Agent · Validator Satellite Pillars */}
        <group ref={arenaPillarsRef} position={[0, 1.1, 0]}>
          {[
            { angle: 0, color: '#35D9F2', label: 'RAG' },
            { angle: (Math.PI * 2) / 3, color: '#A78BFA', label: 'AGENT' },
            { angle: (Math.PI * 4) / 3, color: '#D6B36A', label: 'VALIDATOR' },
          ].map((sat, idx) => (
            <group key={idx} position={[Math.cos(sat.angle) * 3.8, 0.65, Math.sin(sat.angle) * 3.8]}>
              <mesh castShadow>
                <octahedronGeometry args={[0.42, 0]} />
                <meshStandardMaterial color={sat.color} emissive={sat.color} emissiveIntensity={0.95} />
              </mesh>
              {activeZone === 'arena' && (
                <Html position={[0, 0.85, 0]} center distanceFactor={26}>
                  <span className="px-2 py-0.5 rounded bg-[#080B1E]/90 border border-white/20 text-[9px] font-bold text-white">
                    {sat.label}
                  </span>
                </Html>
              )}
            </group>
          ))}
        </group>

        <ZoneLabel
          position={[0, 5.45, -2.4]}
          code={ZONES.arena.code}
          title={ZONES.arena.name}
          color={ZONES.arena.color}
          active={activeZone === 'arena'}
          onClick={() => onSelectZone('arena')}
        />
      </group>
    </group>
  );
}
