const toneStyles = {
  emerald: 'border-emerald-400/30 bg-emerald-500/10 text-emerald-100',
  blue: 'border-blue-400/30 bg-blue-500/10 text-blue-100',
  amber: 'border-amber-400/30 bg-amber-500/10 text-amber-100',
  gray: 'border-gray-500/30 bg-gray-700/35 text-gray-100',
  rose: 'border-rose-400/30 bg-rose-500/10 text-rose-100',
};

const valueToneStyles = {
  emerald: 'text-emerald-300',
  blue: 'text-blue-300',
  amber: 'text-amber-300',
  gray: 'text-gray-200',
  rose: 'text-rose-300',
};

const SummaryStat = ({ label, value, detail, tone = 'gray' }) => (
  <div className="rounded-2xl border border-white/10 bg-black/25 p-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]">
    <div className="text-[11px] uppercase tracking-[0.18em] text-gray-500">{label}</div>
    <div className={`mt-1 text-lg font-black ${valueToneStyles[tone] || valueToneStyles.gray}`}>{value}</div>
    {detail && <div className="mt-1 text-xs leading-relaxed text-gray-500">{detail}</div>}
  </div>
);

const WorkspaceEvidenceSummary = ({
  laneLabel,
  title,
  subtitle,
  statusLabel,
  statusDetail,
  statusTone = 'gray',
  stats = [],
  className = '',
}) => (
  <section
    className={`arena-glass-strong overflow-hidden rounded-3xl ${className}`}
    aria-label={title ? `${title} evidence summary` : 'Evidence summary'}
  >
    <div className="border-b border-white/10 bg-black/20 p-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          {laneLabel && (
            <div className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">
              {laneLabel}
            </div>
          )}
          <h3 className="arena-title mt-1 text-2xl font-black text-white">{title}</h3>
          {subtitle && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-gray-400">{subtitle}</p>}
        </div>
        {statusLabel && (
          <div className={`rounded-2xl border px-4 py-3 text-sm shadow-lg ${toneStyles[statusTone] || toneStyles.gray}`}>
            <div className="font-bold">{statusLabel}</div>
            {statusDetail && <div className="mt-1 text-xs opacity-85">{statusDetail}</div>}
          </div>
        )}
      </div>
    </div>

    <div className="grid gap-3 p-5 md:grid-cols-2 xl:grid-cols-4">
      {stats.map(stat => (
        <SummaryStat
          key={stat.label}
          label={stat.label}
          value={stat.value}
          detail={stat.detail}
          tone={stat.tone}
        />
      ))}
    </div>
  </section>
);

export default WorkspaceEvidenceSummary;
