/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        terracotta: '#B95116',
        cream: '#F5F0DF',
        ivory: '#FFF9E9',
        charcoal: '#211A15',
        chocolate: '#3A2117',
        butter: '#E9B949',
        tomato: '#B8412D',
        lettuce: '#637D45',
        'lettuce-ink': '#455A2E',
      },
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
