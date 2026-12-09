import type { ReactNode } from 'react'

type Props = { side: 'left' | 'right'; label: string; open: boolean; onToggle: () => void; children: ReactNode }

export default function Sidebar({ side, label, open, onToggle, children }: Props) {
  return (
    <div className={`${side}col${open ? '' : ' closed'}`}>
      <button className="coltoggle" aria-expanded={open} onClick={onToggle}>
        <span>{label}</span>
        <span aria-hidden="true">{open ? 'Hide' : 'Show'}</span>
      </button>
      <div hidden={!open}>{children}</div>
    </div>
  )
}
