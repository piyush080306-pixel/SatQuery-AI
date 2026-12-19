import { Satellite, Github, Twitter, Linkedin } from 'lucide-react';

const cols = [
  {
    title: 'Platform',
    links: ['Capabilities', 'Architecture', 'Analysis Console', 'Model Registry'],
  },
  {
    title: 'Research',
    links: ['BigEarthNet.txt', 'VRSBench', 'RSVQA', 'CDVQA'],
  },
  {
    title: 'Resources',
    links: ['API Documentation', 'Docker Setup', 'Milestones', 'README'],
  },
];

export default function Footer() {
  return (
    <footer className="relative pt-20 pb-10 border-t border-white/5">
      <div className="absolute inset-0 bg-radial-glow opacity-30" />
      <div className="section-pad relative">
        <div className="grid md:grid-cols-12 gap-10 mb-12">
          <div className="md:col-span-5">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-500 to-teal-600 flex items-center justify-center">
                <Satellite className="w-5 h-5 text-ink-950" strokeWidth={2.4} />
              </div>
              <span className="font-display font-bold text-base text-white">
                SatQuery<span className="text-cyan-400"> AI</span>
              </span>
            </div>
            <p className="text-sm text-ink-400 leading-relaxed max-w-sm">
              An agentic vision-language intelligence platform for multimodal remote-sensing image
              analysis. Evidence-grounded answers from specialist models — never fabricated.
            </p>
            <div className="flex items-center gap-2 mt-6">
              {[Github, Twitter, Linkedin].map((Icon, i) => (
                <a
                  key={i}
                  href="#"
                  className="w-9 h-9 grid place-items-center rounded-md glass text-ink-300 hover:text-white hover:bg-white/10 transition-colors"
                >
                  <Icon className="w-4 h-4" />
                </a>
              ))}
            </div>
          </div>

          {cols.map((c) => (
            <div key={c.title} className="md:col-span-2">
              <h4 className="text-xs font-mono uppercase tracking-wider text-ink-400 mb-3">
                {c.title}
              </h4>
              <ul className="space-y-2">
                {c.links.map((l) => (
                  <li key={l}>
                    <a href="#" className="text-sm text-ink-300 hover:text-cyan-300 transition-colors">
                      {l}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}

          <div className="md:col-span-1" />
        </div>

        <div className="pt-8 border-t border-white/5 flex flex-col md:flex-row items-center justify-between gap-3">
          <p className="text-xs text-ink-500">
            © 2026 SatQuery AI · Remote-Sensing Intelligence Platform
          </p>
          <p className="text-[10px] font-mono text-ink-600">
            Built with FastAPI · PyTorch · Transformers · PostGIS · Celery
          </p>
        </div>
      </div>
    </footer>
  );
}
