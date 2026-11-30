import { Link } from 'react-router-dom';
import Header from '../components/Header';

export default function AssistantPage() {
  return (
    <div className="min-h-screen bg-terracotta text-cream flex flex-col">
      <Header />

      <main className="flex-1 flex flex-col justify-center max-w-2xl mx-auto w-full px-6 py-12">
        <p className="text-xs font-sans uppercase tracking-widest text-cream/70 mb-3">
          Assistant
        </p>
        <h1 className="font-serif text-4xl md:text-5xl font-bold uppercase leading-tight mb-4">
          MEALMATE ASSISTANT
        </h1>
        <p className="text-sm font-sans text-cream/80 mb-8 max-w-md leading-relaxed">
          Placeholder assistant page. Voice ordering and price comparison will be wired here next.
        </p>
        <Link
          to="/"
          className="inline-flex items-center self-start bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-6 py-3 rounded-full hover:bg-butter transition-colors"
        >
          ← Back to Home
        </Link>
      </main>
    </div>
  );
}
