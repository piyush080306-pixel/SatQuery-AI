import { Satellite, ScanLine, ArrowRight, Activity, Cpu, Database } from 'lucide-react';

const HERO_IMG =
  'https://images.pexels.com/photos/30596225/pexels-photo-30596225.jpeg?auto=compress&cs=tinysrgb&h=650&w=940';

const stats = [
  { icon: Cpu, label: 'Specialist models', value: '6' },
  { icon: Activity, label: 'Task workflows', value: '5' },
  { icon: Database, label: 'Benchmarks', value: '4' },
];

export default function Hero() {
  return (
    <section id="top" className="relative pt-28 pb-20 overflow-hidden">
      {/* background layers */}
      <div className="absolute inset-0 bg-grid-pattern bg-[size:56px_56px] opacity-40" />
      <div className="absolute inset-0 bg-radial-glow" />
      <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-ink-950 to-transparent" />

      <div className="section-pad relative">
        <div className="grid lg:grid-cols-12 gap-12 items-center">
          {/* left: copy */}
          <div className="lg:col-span-7 animate-fade-up">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full glass text-xs text-ink-200 mb-6">
              <span className="relative flex w-2 h-2">
                <span className="absolute inset-0 rounded-full bg-emerald-400 animate-pulse-ring" />
                <span className="relative w-2 h-2 rounded-full bg-emerald-400" />
              </span>
              Agentic Vision-Language Intelligence Platform
            </div>

            <h1 className="font-display font-bold text-4xl md:text-5xl lg:text-6xl leading-[1.05] tracking-tight text-white">
              Ask questions of the
              <br />
              <span className="gradient-text">planet from orbit.</span>
            </h1>

            <p className="mt-6 text-lg text-ink-300 max-w-xl leading-relaxed">
              SatQuery AI is a multimodal remote-sensing analysis platform. Upload satellite
              imagery, ask in plain language, and receive evidence-grounded answers from a suite
              of specialist vision-language, change-detection, and cross-modal fusion models.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <a
                href="#console"
                className="group inline-flex items-center gap-2 px-5 py-3 rounded-md bg-cyan-500 text-ink-950 font-medium hover:bg-cyan-400 transition-colors"
              >
                Try the analysis console
                <ArrowRight className="w-4 h-4 group-hover:translate-x-0.5 transition-transform" />
              </a>
              <a
                href="#capabilities"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-md glass text-white hover:bg-white/10 transition-colors"
              >
                Explore capabilities
              </a>
            </div>

            <div className="mt-12 grid grid-cols-3 gap-4 max-w-md">
              {stats.map((s) => (
                <div key={s.label} className="glass rounded-lg px-4 py-3">
                  <s.icon className="w-4 h-4 text-cyan-400 mb-2" />
                  <div className="font-display text-2xl font-bold text-white">{s.value}</div>
                  <div className="text-[11px] text-ink-400 uppercase tracking-wider">
                    {s.label}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* right: visual */}
          <div className="lg:col-span-5 animate-fade-in-slow">
            <div className="relative">
              <div className="absolute -inset-4 bg-gradient-to-tr from-cyan-500/20 to-teal-500/10 rounded-3xl blur-2xl" />
              <div className="relative glass-strong rounded-2xl overflow-hidden">
                <div className="relative aspect-[4/5] overflow-hidden">
                  <img
                    src={HERO_IMG}
                    alt="Earth from orbit"
                    className="w-full h-full object-cover"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-ink-950 via-ink-950/20 to-transparent" />

                  {/* scanning overlay */}
                  <div className="absolute inset-0 overflow-hidden pointer-events-none">
                    <div className="absolute inset-x-0 h-16 bg-gradient-to-b from-cyan-400/20 to-transparent animate-scan" />
                  </div>

                  {/* HUD chips */}
                  <div className="absolute top-4 left-4 flex items-center gap-2 px-2.5 py-1.5 rounded-md bg-ink-950/70 backdrop-blur border border-cyan-500/30">
                    <ScanLine className="w-3.5 h-3.5 text-cyan-400" />
                    <span className="text-[11px] font-mono text-cyan-300">ANALYZING</span>
                  </div>
                  <div className="absolute top-4 right-4 px-2.5 py-1.5 rounded-md bg-ink-950/70 backdrop-blur border border-white/10">
                    <span className="text-[11px] font-mono text-ink-200">EPSG:32643</span>
                  </div>

                  {/* bottom card */}
                  <div className="absolute bottom-4 inset-x-4 glass-strong rounded-lg p-3.5">
                    <div className="flex items-center gap-2 mb-2">
                      <Satellite className="w-4 h-4 text-cyan-400" />
                      <span className="text-xs font-mono text-ink-200">scene_0421.tif</span>
                      <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 font-mono">
                        OPTICAL
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2 text-center">
                      <div>
                        <div className="text-[10px] text-ink-400 uppercase">Bands</div>
                        <div className="text-sm font-mono text-white">4</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-ink-400 uppercase">Size</div>
                        <div className="text-sm font-mono text-white">1024²</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-ink-400 uppercase">Res</div>
                        <div className="text-sm font-mono text-white">10m</div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* floating orbit accent */}
              <div className="absolute -top-6 -right-6 w-28 h-28 hidden md:block">
                <div className="relative w-full h-full">
                  <div className="absolute inset-0 rounded-full border border-cyan-500/20" />
                  <div className="absolute inset-3 rounded-full border border-cyan-500/10" />
                  <div className="absolute top-1/2 left-1/2 w-2 h-2 -mt-1 -ml-1 rounded-full bg-cyan-400 animate-orbit shadow-[0_0_12px_rgba(34,211,238,0.8)]" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
