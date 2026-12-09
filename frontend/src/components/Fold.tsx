import type { ReactNode } from 'react'

/** A section the reader can open and close. */
export default function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="fold" open>
      <summary>{title}</summary>
      {children}
    </details>
  )
}
