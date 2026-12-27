'use client';

import { Component, Suspense, useEffect, useState, type ReactNode } from 'react';
import { Canvas } from '@react-three/fiber';
import { Sparkles } from '@react-three/drei';
import { ZONES, type AgentAnimationState, type VideoId, type ZoneId } from '../../data/worldData';
import type { CitationStatus } from '../../types/legal';
import { AiAssistantCharacter } from './AiAssistantCharacter';
import { CameraRig, type CameraRequest } from './CameraRig';
import { LegalCitadel } from './LegalCitadel';
import { Zones3D } from './Zones3D';

export function checkWebGLSupport(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    const canvas = document.createElement('canvas');
    const ctx =
      window.WebGLRenderingContext &&
      (canvas.getContext('webgl2') || canvas.getContext('webgl') || canvas.getContext('experimental-webgl'));
    return Boolean(ctx);
  } catch {
    return false;
  }
}

class WebGLErrorBoundary extends Component<
  { onError: () => void; children: ReactNode },
  { hasError: boolean }
> {
  constructor(props: { onError: () => void; children: ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): { hasError: boolean } {
    return { hasError: true };
  }

  componentDidCatch() {
    this.props.onError();
  }

  render() {
    if (this.state.hasError) return null;
    return this.props.children;
  }
}

interface LegalCampus3DProps {
  activeZone: ZoneId;
  selectedDomainId: string;
  agentAnim: AgentAnimationState;
  agentTargetPos: [number, number, number];
  agentLookTarget: [number, number, number];
  cameraRequest: CameraRequest;
  zoomDeltaRequest: { factor: number; nonce: number } | null;
  validatorStatus: CitationStatus;
  onSelectZone: (zoneId: ZoneId) => void;
  onSelectDomain: (domainId: string, worldPos: [number, number, number]) => void;
  onClickAgent: () => void;
  onAgentAnimChange: (anim: AgentAnimationState) => void;
  onOpenVideo: (videoId: VideoId) => void;
  onWebGLUnsupported: () => void;
}

export function LegalCampus3D({
  activeZone,
  selectedDomainId,
  agentAnim,
  agentTargetPos,
  agentLookTarget,
  cameraRequest,
  zoomDeltaRequest,
  validatorStatus,
  onSelectZone,
  onSelectDomain,
  onClickAgent,
  onAgentAnimChange,
  onOpenVideo,
  onWebGLUnsupported,
}: LegalCampus3DProps) {
  const [webglReady, setWebglReady] = useState<boolean>(() =>
    typeof window !== 'undefined' ? checkWebGLSupport() : false
  );

  useEffect(() => {
    if (!checkWebGLSupport()) {
      setWebglReady(false);
      onWebGLUnsupported();
    } else {
      setWebglReady(true);
    }
  }, [onWebGLUnsupported]);

  if (!webglReady) return null;

  return (
    <WebGLErrorBoundary
      onError={() => {
        setWebglReady(false);
        onWebGLUnsupported();
      }}
    >
      <Canvas
        shadows
        dpr={[1, 1.75]}
        camera={{ position: ZONES.overview.cameraPos, fov: 42, near: 0.5, far: 220 }}
        gl={{ antialias: true, powerPreference: 'high-performance' }}
        onCreated={({ gl }) => {
          gl.setClearColor('#080B1E', 1);
          const canvasEl = gl.domElement;
          canvasEl.addEventListener(
            'webglcontextlost',
            (ev) => {
              ev.preventDefault();
              setWebglReady(false);
              onWebGLUnsupported();
            },
            false
          );
        }}
        className="w-full h-full"
      >
      <color attach="background" args={['#080B1E']} />
      <fogExp2 attach="fog" args={['#160E33', 0.0082]} />

      {/* Mystical Dark Fantasy Violet, Cyan & Warm Gold Key Lighting */}
      <hemisphereLight args={['#DDD6FE', '#080B1E', 1.15]} />
      <directionalLight
        position={[24, 34, 22]}
        intensity={1.55}
        color="#F4DDA8"
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <directionalLight position={[-22, 16, -18]} intensity={0.75} color="#22D3EE" />
      <pointLight position={[0, 8, 0]} intensity={1.8} distance={28} color="#22D3EE" />
      <pointLight position={[0, 6, -18]} intensity={1.4} distance={20} color="#3B82F6" />

      {/* Ambient Technology Dust */}
      <Sparkles count={90} scale={[58, 18, 58]} size={2.2} speed={0.28} opacity={0.55} color="#22D3EE" />
      <Sparkles count={40} scale={[50, 14, 50]} size={1.8} speed={0.2} opacity={0.4} color="#D4AF37" />

      <Suspense fallback={null}>
        <LegalCitadel active={activeZone === 'overview'} onSelect={() => onSelectZone('overview')} />
        <Zones3D
          activeZone={activeZone}
          selectedDomainId={selectedDomainId}
          validatorStatus={validatorStatus}
          onSelectZone={onSelectZone}
          onSelectDomain={onSelectDomain}
          onOpenVideo={onOpenVideo}
        />
        <AiAssistantCharacter
          targetPosition={agentTargetPos}
          lookTarget={agentLookTarget}
          animationState={agentAnim}
          onSelect={onClickAgent}
          onAnimationChange={onAgentAnimChange}
        />
      </Suspense>

      <CameraRig cameraRequest={cameraRequest} zoomDeltaRequest={zoomDeltaRequest} />
      </Canvas>
    </WebGLErrorBoundary>
  );
}
