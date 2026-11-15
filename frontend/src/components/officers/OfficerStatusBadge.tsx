interface OfficerStatusBadgeProps {
  isActive: boolean
  onDark?: boolean
}

export function OfficerStatusBadge({
  isActive,
  onDark = false,
}: OfficerStatusBadgeProps) {
  const activeClasses = onDark
    ? 'bg-emerald-400/15 text-emerald-300 ring-emerald-400/30'
    : 'bg-emerald-50 text-emerald-700 ring-emerald-200'
  const archivedClasses = onDark
    ? 'bg-white/10 text-cream-200 ring-white/20'
    : 'bg-cream-100 text-ink-500 ring-cream-300'

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${
        isActive ? activeClasses : archivedClasses
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          isActive ? 'bg-emerald-500' : 'bg-ink-500/60'
        }`}
        aria-hidden="true"
      />
      {isActive ? 'Active' : 'Archived'}
    </span>
  )
}
