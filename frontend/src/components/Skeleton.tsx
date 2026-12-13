// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { CSSProperties, ReactNode } from 'react'

// Branded loading placeholders: grey shapes with a soft shimmer, in the place and shape of the
// content that is loading, instead of a blank area or a spinner (see styles/motion.css).

type Size = number | string

export function Skeleton({
  width = '100%',
  height = 14,
  radius,
  className,
}: {
  width?: Size
  height?: Size
  radius?: Size
  className?: string
}) {
  const style: CSSProperties = { width, height, borderRadius: radius }
  return (
    <span
      className={['skeleton', className].filter(Boolean).join(' ')}
      style={style}
      aria-hidden="true"
    />
  )
}

// A few lines of text; the last one shorter, like a real paragraph.
export function SkeletonText({ lines = 3, width = '100%' }: { lines?: number; width?: Size }) {
  return (
    <span className="skeleton-text" style={{ width }} aria-hidden="true">
      {Array.from({ length: lines }, (_, index) => (
        <Skeleton key={index} width={index === lines - 1 && lines > 1 ? '60%' : '100%'} />
      ))}
    </span>
  )
}

// What screen readers hear while the placeholders show; `label` says what is loading.
export function LoadingRegion({
  label,
  className,
  children,
}: {
  label: string
  className?: string
  children: ReactNode
}) {
  return (
    <div
      className={['skeleton-region', className].filter(Boolean).join(' ')}
      role="status"
      aria-busy="true"
    >
      <span className="visually-hidden">{label}</span>
      {children}
    </div>
  )
}

// A card-shaped placeholder: a title line, a big number or picture, and a few lines.
export function SkeletonCard({ lines = 2, media = false }: { lines?: number; media?: boolean }) {
  return (
    <div className="card skeleton-card" aria-hidden="true">
      <Skeleton width="45%" height={16} />
      {media && <Skeleton height={96} radius={8} />}
      <SkeletonText lines={lines} />
    </div>
  )
}

// A list of rows with a picture, a name and a value on the right.
export function SkeletonRows({ rows = 5 }: { rows?: number }) {
  return (
    <div className="skeleton-rows" aria-hidden="true">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="skeleton-row">
          <Skeleton width={32} height={32} radius={8} />
          <Skeleton width={`${50 - (index % 3) * 8}%`} />
          <Skeleton width={56} />
        </div>
      ))}
    </div>
  )
}
