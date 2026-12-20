// Schéma original : une application appelle une API unique qui distribue vers quatre familles de modèles.
export function HeroIllustration() {
  const nodes = [
    { y: 40, glyph: 'Aa', label: 'TEXT AI' },
    { y: 128, glyph: '{ }', label: 'CODE AI' },
    { y: 226, glyph: '▣', label: 'IMAGE AI' },
    { y: 314, glyph: '▶', label: 'VIDEO AI' },
  ];

  return (
    <svg
      viewBox="0 0 560 420"
      role="img"
      aria-label="Schéma : votre application appelle une API unique DARK AI CLOUD qui distribue les requêtes vers les modèles texte, code, image et vidéo"
      className="h-auto w-full"
    >
      <defs>
        <linearGradient id="hero-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#3b82f6" />
          <stop offset="1" stopColor="#8b5cf6" />
        </linearGradient>
        <radialGradient id="hero-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#6366f1" stopOpacity="0.3" />
          <stop offset="1" stopColor="#6366f1" stopOpacity="0" />
        </radialGradient>
      </defs>

      <circle cx="280" cy="210" r="175" fill="url(#hero-glow)" />

      <g fill="none" stroke="url(#hero-g)" strokeWidth="1.5" strokeDasharray="6 6" opacity="0.85" className="animate-dash">
        <path d="M130 210H226" />
        {nodes.map((n) => (
          <path key={n.label} d={`M334 210C386 210 386 ${n.y + 22} 440 ${n.y + 22}`} />
        ))}
      </g>

      <g>
        <rect x="20" y="158" width="110" height="104" rx="14" fill="#0b1120" stroke="#25325a" />
        <text x="75" y="204" textAnchor="middle" fill="#93c5fd" fontSize="22" fontFamily="monospace" fontWeight="700">
          {'</>'}
        </text>
        <text x="75" y="232" textAnchor="middle" fill="#94a3b8" fontSize="12">
          Votre app
        </text>
      </g>

      <g className="animate-float">
        <path d="M280 146 334 178v64l-54 32-54-32v-64Z" fill="#0b1120" stroke="url(#hero-g)" strokeWidth="2" />
        <text x="280" y="218" textAnchor="middle" fill="#fff" fontSize="24" fontWeight="700" letterSpacing="2">
          API
        </text>
        <text x="280" y="304" textAnchor="middle" fill="#94a3b8" fontSize="11" letterSpacing="3">
          DARK AI CLOUD
        </text>
      </g>

      {nodes.map((n) => (
        <g key={n.label}>
          <rect x="440" y={n.y} width="112" height="44" rx="10" fill="#0b1120" stroke="#25325a" />
          <text x="462" y={n.y + 28} textAnchor="middle" fill="#a5b4fc" fontSize="15" fontWeight="600">
            {n.glyph}
          </text>
          <text x="512" y={n.y + 27} textAnchor="middle" fill="#e2e8f0" fontSize="12" fontWeight="600">
            {n.label}
          </text>
        </g>
      ))}
    </svg>
  );
}
