import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          deep: '#080B1E',
          DEFAULT: '#160E33',
          mid: '#21123F',
          hover: '#2B1B54',
        },
        legalBlue: {
          DEFAULT: '#8B5CF6',
          glow: '#6366F1',
          light: '#1E1B4B',
          ice: '#35D9F2',
        },
        bronzeGold: {
          DEFAULT: '#D6B36A',
          soft: '#F4DDA8',
          dark: '#A67C00',
        },
        aiCyan: {
          DEFAULT: '#35D9F2',
          deep: '#0891B2',
        },
        surface: '#080B1E',
        ink: {
          DEFAULT: '#F1F5FF',
          muted: '#CBD5E1',
        },
      },
      boxShadow: {
        glass: '0 16px 40px rgba(4, 5, 18, 0.55), inset 0 1px 0 rgba(53, 217, 242, 0.14)',
        cyanGlow: '0 0 24px rgba(53, 217, 242, 0.38)',
        goldGlow: '0 0 24px rgba(214, 179, 106, 0.35)',
        violetGlow: '0 0 24px rgba(139, 92, 246, 0.38)',
      },
    },
  },
  plugins: [],
};

export default config;
