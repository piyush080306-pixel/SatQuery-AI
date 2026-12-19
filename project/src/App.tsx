import Navbar from '@/components/Navbar';
import Hero from '@/components/Hero';
import Capabilities from '@/components/Capabilities';
import Architecture from '@/components/Architecture';
import AnalysisConsole from '@/components/AnalysisConsole';
import ModelsRegistry from '@/components/ModelsRegistry';
import Benchmarks from '@/components/Benchmarks';
import History from '@/components/History';
import Footer from '@/components/Footer';

export default function App() {
  return (
    <div className="min-h-screen bg-ink-950 text-ink-100">
      <Navbar />
      <main>
        <Hero />
        <Capabilities />
        <Architecture />
        <AnalysisConsole />
        <ModelsRegistry />
        <Benchmarks />
        <History />
      </main>
      <Footer />
    </div>
  );
}
