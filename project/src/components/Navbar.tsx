import { Satellite, Github, Menu, X } from 'lucide-react';
import { useState, useEffect } from 'react';

const links = [
  { label: 'Platform', href: '#platform' },
  { label: 'Capabilities', href: '#capabilities' },
  { label: 'Architecture', href: '#architecture' },
  { label: 'Console', href: '#console' },
  { label: 'Models', href: '#models' },
  { label: 'Benchmarks', href: '#benchmarks' },
  { label: 'History', href: '#history' },
];

export default function Navbar() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <header
      className={`fixed top-0 inset-x-0 z-50 transition-all duration-300 ${
        scrolled ? 'glass-strong shadow-lg shadow-ink-950/40' : 'bg-transparent'
      }`}
    >
      <nav className="section-pad h-16 flex items-center justify-between">
        <a href="#top" className="flex items-center gap-2.5 group">
          <div className="relative">
            <div className="absolute inset-0 rounded-lg bg-cyan-500/40 blur-md group-hover:bg-cyan-400/60 transition-colors" />
            <div className="relative w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-500 to-teal-600 flex items-center justify-center">
              <Satellite className="w-5 h-5 text-ink-950" strokeWidth={2.4} />
            </div>
          </div>
          <div className="flex flex-col leading-none">
            <span className="font-display font-bold text-base tracking-tight text-white">
              SatQuery<span className="text-cyan-400"> AI</span>
            </span>
            <span className="text-[10px] text-ink-400 tracking-wider uppercase">
              Remote-Sensing Intelligence
            </span>
          </div>
        </a>

        <div className="hidden md:flex items-center gap-1">
          {links.map((l) => (
            <a
              key={l.href}
              href={l.href}
              className="px-3.5 py-2 text-sm text-ink-300 hover:text-white rounded-md hover:bg-white/5 transition-colors"
            >
              {l.label}
            </a>
          ))}
        </div>

        <div className="hidden md:flex items-center gap-3">
          <a
            href="#"
            className="w-9 h-9 grid place-items-center rounded-md text-ink-300 hover:text-white hover:bg-white/5 transition-colors"
            aria-label="Source"
          >
            <Github className="w-4 h-4" />
          </a>
          <a
            href="#console"
            className="px-4 py-2 text-sm font-medium rounded-md bg-cyan-500 text-ink-950 hover:bg-cyan-400 transition-colors"
          >
            Launch Console
          </a>
        </div>

        <button
          className="md:hidden w-9 h-9 grid place-items-center rounded-md text-ink-200 hover:bg-white/5"
          onClick={() => setOpen((v) => !v)}
          aria-label="Menu"
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </nav>

      {open && (
        <div className="md:hidden glass-strong border-t border-white/5 animate-fade-in">
          <div className="section-pad py-4 flex flex-col gap-1">
            {links.map((l) => (
              <a
                key={l.href}
                href={l.href}
                onClick={() => setOpen(false)}
                className="px-3 py-2.5 text-sm text-ink-200 hover:text-white rounded-md hover:bg-white/5"
              >
                {l.label}
              </a>
            ))}
            <a
              href="#console"
              onClick={() => setOpen(false)}
              className="mt-2 px-4 py-2.5 text-center text-sm font-medium rounded-md bg-cyan-500 text-ink-950"
            >
              Launch Console
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
