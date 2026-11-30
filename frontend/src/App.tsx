import { useState } from 'react';
import HeroSection from './components/HeroSection';
import Header from './components/Header';
import Footer from './components/Footer';

function App() {
  const [inputValue, setInputValue] = useState('');

  return (
    <div className="min-h-screen bg-terracotta text-cream">
      <Header />
      <main>
        <HeroSection inputValue={inputValue} setInputValue={setInputValue} />
      </main>
      <Footer />
    </div>
  );
}

export default App;
