interface PageHeaderProps {
  titleLeading: string;
  titleAccent: string;
  subtitle: string;
}

export function PageHeader({ titleLeading, titleAccent, subtitle }: PageHeaderProps) {
  return (
    <div className="space-y-1.5 pb-1">
      <h1 className="text-2xl font-extrabold tracking-tight text-white sm:text-3xl">
        {titleLeading} <span style={{ color: "var(--theme-accent)" }}>{titleAccent}</span>
      </h1>
      <p className="text-xs text-[var(--text-secondary)] sm:text-sm">{subtitle}</p>
      <div className="pt-0.5">
        <div className="hero-accent-line h-[3px] w-[60px] rounded-full" />
      </div>
    </div>
  );
}
