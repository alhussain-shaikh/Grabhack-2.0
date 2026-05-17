/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        mono: ['IBM Plex Mono', 'monospace']
      },
      colors: {
        grab: {
          green: '#00B14F',
          deep: '#003D2B'
        },
        ink: {
          950: '#0B0D0C',
          900: '#111412',
          850: '#171B18',
          800: '#1F2521',
          700: '#29332D'
        }
      }
    }
  },
  plugins: []
};

