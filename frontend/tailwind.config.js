/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        terracotta: '#B85116',
        cream: '#F5F0DF',
        charcoal: '#171411',
        chocolate: '#321A12',
        butter: '#E9B949',
        tomato: '#B8412D',
        lettuce: '#5D7D45',
      },
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
