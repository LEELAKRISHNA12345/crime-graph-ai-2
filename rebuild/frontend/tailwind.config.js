/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#070b14',
          900: '#0b1324',
          850: '#0f1a30',
          800: '#142240',
          700: '#1c315c',
          600: '#27447e',
        },
        cyan: {
          400: '#22d3ee',
          500: '#06b6d4',
          600: '#0891b2',
        },
        evidence: {
          gold: '#eab308',
          verified: '#10b981',
          contradicted: '#ef4444',
          provisional: '#f59e0b',
        }
      },
    },
  },
  plugins: [],
}
