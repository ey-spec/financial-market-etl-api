import bullHeroImg from "@/assets/bull-hero.jpg";

/**
 * Hero banner matching the institutional reference:
 * - Left: "Market Overview" (white + theme-colored "Overview"), subtitle, short glowing accent line
 * - Right: Faint dotted world map + green/red rising candlesticks + electric-blue 3D charging bull facing left
 */
export function OverviewHero() {
  return (
    <section
      aria-label="Market Overview Header"
      className="relative flex min-h-[134px] items-center justify-between overflow-hidden rounded-2xl border border-border/50 bg-[var(--app-background)]/60 px-5 py-4 sm:px-7"
    >
      {/* Subtle ambient glow behind the artwork */}
      <div
        className="pointer-events-none absolute right-12 top-1/2 h-44 w-96 -translate-y-1/2 rounded-full blur-3xl"
        style={{ background: "var(--theme-accent-soft)" }}
        aria-hidden="true"
      />

      {/* Faint Dotted World Map + Rising Candlesticks Backdrop (Right Half) */}
      <div
        className="pointer-events-none absolute inset-y-0 right-0 w-full overflow-hidden md:w-[62%]"
        aria-hidden="true"
      >
        {/* Dotted World Map SVG (theme-tinted) */}
        <svg
          viewBox="0 0 640 200"
          fill="none"
          className="absolute inset-0 h-full w-full opacity-35"
          preserveAspectRatio="xMidYMid slice"
        >
          <defs>
            <pattern id="world-dots" x="0" y="0" width="9" height="9" patternUnits="userSpaceOnUse">
              <circle cx="2" cy="2" r="1.3" fill="var(--theme-accent)" opacity="0.65" />
            </pattern>
            <radialGradient id="map-fade" cx="55%" cy="50%" r="55%">
              <stop offset="0%" stopColor="white" stopOpacity="1" />
              <stop offset="100%" stopColor="white" stopOpacity="0" />
            </radialGradient>
            <mask id="world-mask">
              <rect width="640" height="200" fill="url(#map-fade)" />
              {/* Rough continent silhouettes */}
            </mask>
          </defs>
          <g mask="url(#world-mask)">
            {/* North America */}
            <path d="M55 34 L165 26 L188 55 L145 92 L112 104 L85 82 Z" fill="url(#world-dots)" />
            {/* South America */}
            <path d="M138 112 L185 118 L196 155 L162 186 L142 152 Z" fill="url(#world-dots)" />
            {/* Europe & Africa */}
            <path d="M275 30 L355 24 L375 58 L325 74 L282 62 Z" fill="url(#world-dots)" />
            <path d="M285 82 L365 80 L385 128 L345 178 L302 150 L278 112 Z" fill="url(#world-dots)" />
            {/* Asia & Australia */}
            <path d="M382 26 L535 28 L565 78 L508 112 L422 98 L385 65 Z" fill="url(#world-dots)" />
            <path d="M495 132 L565 130 L578 168 L522 178 L492 156 Z" fill="url(#world-dots)" />
          </g>

          {/* Thin glowing financial trend lines */}
          <path
            d="M190 155 C265 142, 315 112, 395 118 C465 124, 515 72, 628 34"
            stroke="var(--theme-accent)"
            strokeWidth="1.4"
            strokeOpacity="0.55"
          />
          <path
            d="M235 172 C310 155, 365 142, 435 125 C500 108, 545 88, 632 62"
            stroke="var(--theme-accent)"
            strokeWidth="1"
            strokeOpacity="0.35"
            strokeDasharray="4 4"
          />
        </svg>

        {/* Rising Green & Red Candlesticks on Far Right */}
        <svg
          viewBox="0 0 180 140"
          fill="none"
          className="absolute bottom-2 right-2 hidden h-[116px] w-[160px] opacity-85 sm:block"
        >
          {/* Candle 1 (Red) */}
          <line x1="20" y1="88" x2="20" y2="128" stroke="#FF3B4E" strokeWidth="1.5" />
          <rect x="15" y="96" width="10" height="20" rx="1.5" fill="#FF3B4E" fillOpacity="0.85" />
          {/* Candle 2 (Green) */}
          <line x1="42" y1="74" x2="42" y2="118" stroke="#22D06B" strokeWidth="1.5" />
          <rect x="37" y="82" width="10" height="26" rx="1.5" fill="#22D06B" fillOpacity="0.9" />
          {/* Candle 3 (Green) */}
          <line x1="64" y1="58" x2="64" y2="104" stroke="#22D06B" strokeWidth="1.5" />
          <rect x="59" y="66" width="10" height="24" rx="1.5" fill="#22D06B" fillOpacity="0.9" />
          {/* Candle 4 (Red) */}
          <line x1="86" y1="64" x2="86" y2="108" stroke="#FF3B4E" strokeWidth="1.5" />
          <rect x="81" y="74" width="10" height="18" rx="1.5" fill="#FF3B4E" fillOpacity="0.85" />
          {/* Candle 5 (Green) */}
          <line x1="108" y1="42" x2="108" y2="92" stroke="#22D06B" strokeWidth="1.5" />
          <rect x="103" y="50" width="10" height="28" rx="1.5" fill="#22D06B" fillOpacity="0.9" />
          {/* Candle 6 (Green) */}
          <line x1="130" y1="26" x2="130" y2="76" stroke="#22D06B" strokeWidth="1.5" />
          <rect x="125" y="34" width="10" height="30" rx="1.5" fill="#22D06B" fillOpacity="0.95" />
          {/* Candle 7 (Green) */}
          <line x1="152" y1="12" x2="152" y2="62" stroke="#22D06B" strokeWidth="1.5" />
          <rect x="147" y="20" width="10" height="28" rx="1.5" fill="#22D06B" />
        </svg>

        {/* 3D Charging Bull Artwork (Blended seamlessly via screen blend + radial mask + theme tint) */}
        <img
          src={bullHeroImg}
          alt="3D Charging Bull Financial Emblem"
          className="theme-artwork-tint absolute right-14 top-1/2 hidden h-[145px] w-auto -translate-y-1/2 select-none object-contain mix-blend-screen sm:block md:right-24 lg:right-28"
          style={{
            WebkitMaskImage: "radial-gradient(ellipse 74% 78% at 54% 50%, black 58%, transparent 100%)",
            maskImage: "radial-gradient(ellipse 74% 78% at 54% 50%, black 58%, transparent 100%)",
          }}
        />
      </div>

      {/* Left-to-right readability gradient so hero text always stays crisp */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "linear-gradient(90deg, var(--app-background) 0%, rgba(5,13,36,0.85) 38%, transparent 72%)",
        }}
        aria-hidden="true"
      />

      {/* Left Side: Hero Typography */}
      <div className="relative z-10 max-w-xl space-y-2">
        <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl lg:text-[46px] lg:leading-[1.08]">
          Market <span style={{ color: "var(--theme-accent)" }}>Overview</span>
        </h1>
        <p className="text-sm font-normal text-[var(--text-secondary)] sm:text-[15.5px]">
          Real-time insights. Powerful analytics. Smarter decisions.
        </p>
        <div className="pt-1">
          <div className="hero-accent-line h-[3px] w-[75px] rounded-full" />
        </div>
      </div>
    </section>
  );
}
