/** Design tokens taken from the Nymble/TinyFish reference screenshots. */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#031B1B', bg2: '#062827', card: '#092625', line: 'rgba(0,229,195,0.18)',
        accent: '#00E5C3', ink: '#E7FFF9', muted: '#A6C5C0',
        warn: '#FFB020', danger: '#FF4D4F', ok: '#3DDC97', severe: '#FF2D78',
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'Inter', 'system-ui', 'sans-serif'],
        sans: ['"Space Grotesk"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
