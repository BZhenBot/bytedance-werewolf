const NAV_ITEMS = [
  {
    key: 'live',
    label: 'Live',
    eyebrow: '指挥台',
    detail: '开局 / 观战 / 人机协同',
    status: '实时',
    lane: 'command',
  },
  {
    key: 'history',
    label: 'History',
    eyebrow: '审计台',
    detail: '公开事件与决策链',
    status: '审计',
    lane: 'audit',
  },
  {
    key: 'memory',
    label: 'Memory',
    eyebrow: '审计台',
    detail: '跨局策略与覆盖缺口',
    status: '治理',
    lane: 'audit',
  },
  {
    key: 'reports',
    label: 'Reports',
    eyebrow: '审计台',
    detail: '真实 LLM 证据与门禁',
    status: '证据',
    lane: 'audit',
  },
];

const SECTION_BY_KEY = NAV_ITEMS.reduce((acc, item) => {
  acc[item.key] = item;
  return acc;
}, {});

const NavCard = ({ item, activeTab, onTabChange }) => {
  const isActive = activeTab === item.key;

  return (
    <button
      type="button"
      onClick={() => onTabChange(item.key)}
      aria-current={isActive ? 'page' : undefined}
      aria-label={`${item.label} · ${item.detail}`}
      className={`group relative overflow-hidden rounded-2xl border px-4 py-4 text-left transition ${
        isActive
          ? 'border-amber-300/45 bg-amber-300/95 text-gray-950 shadow-xl shadow-black/25'
          : 'border-white/10 bg-white/[0.035] text-gray-300 hover:border-cyan-300/35 hover:bg-white/[0.08] hover:text-white'
      }`}
    >
      <span className={`absolute inset-y-3 left-0 w-1 rounded-r-full transition ${
        isActive ? 'bg-gray-950/65' : 'bg-cyan-300/0 group-hover:bg-cyan-300/70'
      }`} />
      <span className="flex items-start justify-between gap-3">
        <span>
          <span className={`block text-[10px] font-black uppercase tracking-[0.22em] ${
            isActive ? 'text-gray-800' : 'text-cyan-200/80'
          }`}>
            {item.eyebrow}
          </span>
          <span className="mt-1 block text-sm font-black">{item.label}</span>
          <span className={`mt-1 block text-xs leading-relaxed ${
            isActive ? 'text-gray-800/75' : 'text-gray-500'
          }`}>
            {item.detail}
          </span>
        </span>
        <span className={`rounded-full border px-2 py-1 text-[10px] font-bold ${
          isActive
            ? 'border-gray-950/20 bg-gray-950/10 text-gray-900'
            : 'border-white/10 bg-black/20 text-gray-400'
        }`}>
          {item.status}
        </span>
      </span>
    </button>
  );
};

const MissionNavigation = ({ activeTab, onTabChange }) => {
  const activeSection = SECTION_BY_KEY[activeTab] || SECTION_BY_KEY.live;

  return (
    <nav className="arena-glass mb-5 overflow-hidden rounded-3xl p-2" aria-label="Mission navigation">
      <div className="mb-3 grid gap-2 md:grid-cols-[1.1fr_2fr]">
        <div className="rounded-2xl border border-cyan-400/15 bg-cyan-500/8 px-4 py-3">
          <div className="text-[10px] font-black uppercase tracking-[0.28em] text-cyan-200">Live Ops</div>
          <div className="mt-1 text-sm font-semibold text-white">实时对局</div>
          <div className="mt-1 text-xs text-gray-400">Live · 开局 / 观战 / 人机协同</div>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3">
          <div className="text-[10px] font-black uppercase tracking-[0.28em] text-amber-200">Audit Ops</div>
          <div className="mt-1 text-sm font-semibold text-white">历史 / 记忆 / 报告</div>
          <div className="mt-1 text-xs text-gray-400">History / Memory / Reports · 证据链与可见性</div>
        </div>
      </div>

      <div className="mb-3 flex flex-col gap-2 rounded-2xl border border-white/10 bg-black/15 px-4 py-3 text-xs text-gray-400 sm:flex-row sm:items-center sm:justify-between">
        <span className="uppercase tracking-[0.22em] text-gray-500">Current Section</span>
        <span className="font-semibold text-white">
          {activeSection.eyebrow} · {activeSection.label} · {activeSection.detail}
        </span>
      </div>

      <div className="grid gap-2 lg:grid-cols-[1.15fr_1.85fr]">
        {NAV_ITEMS.filter(item => item.lane === 'command').map(item => (
          <NavCard key={item.key} item={item} activeTab={activeTab} onTabChange={onTabChange} />
        ))}

        <div className="grid gap-2 sm:grid-cols-3">
          {NAV_ITEMS.filter(item => item.lane === 'audit').map(item => (
            <NavCard key={item.key} item={item} activeTab={activeTab} onTabChange={onTabChange} />
          ))}
        </div>
      </div>
    </nav>
  );
};

export default MissionNavigation;
