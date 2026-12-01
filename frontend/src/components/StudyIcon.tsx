import type { SVGProps } from 'react'

type Name = 'dashboard' | 'lesson' | 'pack' | 'plus' | 'arrow' | 'practice' | 'search' | 'break'

export function StudyIcon({ name, ...props }: SVGProps<SVGSVGElement> & { name: Name }) {
  const shapes = {
    dashboard: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></>,
    lesson: <><path d="M6 3h10l3 3v15H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" /><path d="M15 3v4h4M8 11h7M8 15h7" /></>,
    pack: <><rect x="5" y="5" width="15" height="16" rx="2" /><path d="M16 2H6a4 4 0 0 0-4 4v11M9 10h7M9 14h5" /></>,
    plus: <path d="M12 5v14M5 12h14" />,
    practice: <><path d="M12 3a9 9 0 1 0 9 9" /><path d="M12 7v5l3 2" /><path d="M17 3h4v4M21 3l-5 5" /></>,
    search: <><circle cx="11" cy="11" r="6.5" /><path d="m20 20-4.2-4.2" /></>,
    arrow: <path d="M5 12h14m-6-6 6 6-6 6" />,
    break: <><rect x="3" y="7" width="18" height="10" rx="4" /><path d="M8 10v4M6 12h4M15.5 11h.01M17.5 13h.01" /></>,
  }
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>{shapes[name]}</svg>
}
