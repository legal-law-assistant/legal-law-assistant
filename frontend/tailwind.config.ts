import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          deep: '#050E22',
          DEFAULT: '#0A1938',
          mid: '#0F2544',
          hover: '#1E3A5F',
        },
        legalBlue: {
          DEFAULT: '#2563EB',
          glow: '#3B82F6',
          light: '#EFF6FF',
          ice: '#E0F2FE',
        },
        bronzeGold: {
          DEFAULT: '#D4AF37',
          soft: '#F3E5AB',
          dark: '#A67C00',
        },
        aiCyan: {
          DEFAULT: '#22D3EE',
          deep: '#0891B2',
        },
        surface: '#F8FAFC',
        ink: {
          DEFAULT: '#0F172A',
          muted: '#64748B',
        },
      },
      boxShadow: {
        glass: '0 16px 40px rgba(4, 12, 32, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.12)',
        cyanGlow: '0 0 24px rgba(34, 211, 238, 0.35)',
        goldGlow: '0 0 24px rgba(212, 175, 55, 0.35)',
      },
    },
  },
  plugins: [],
};

export default config;
