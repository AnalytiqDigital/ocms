interface BrandMarkProps {
  className?: string
}

export function BrandMark({ className = 'h-11 w-11' }: BrandMarkProps) {
  return (
    <img
      src="/images/army-crest.png"
      alt="Nigerian Army crest"
      draggable={false}
      className={`shrink-0 select-none rounded-full object-cover ring-1 ring-gold-500/60 ${className}`}
    />
  )
}
