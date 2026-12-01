export type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'dangerSolid' | 'ghost'

const base =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-[background-color,transform] duration-150 active:translate-y-px focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-60 disabled:active:translate-y-0'

const variants: Record<ButtonVariant, string> = {
  primary: 'bg-brand text-on-brand shadow-[inset_0_1px_0_rgb(255_255_255/0.18),0_1px_3px_rgb(18_83_78/0.3)] hover:bg-brand-hover',
  secondary: 'border border-slate-300 bg-surface text-slate-800 hover:bg-slate-50 dark:border-[#4f7472] dark:bg-[#21393a] dark:text-slate-950 dark:shadow-[inset_0_1px_0_rgb(255_255_255/0.08)] dark:hover:border-[#6a908d] dark:hover:bg-[#28484a] dark:disabled:opacity-45',
  danger: 'border border-red-200 bg-surface text-red-700 hover:bg-red-50 dark:border-red-500/60 dark:bg-red-50 dark:text-red-800',
  dangerSolid: 'bg-red-700 text-white hover:bg-red-800 dark:bg-red-500 dark:text-slate-50 dark:hover:bg-red-700',
  ghost: 'text-slate-700 hover:bg-slate-100',
}

/** Shared by <Button> and button-styled <Link>s. */
export function buttonClass(variant: ButtonVariant = 'primary', extra = '') {
  return `${base} ${variants[variant]} ${extra}`.trim()
}

export const linkClass =
  'rounded-sm font-medium text-indigo-700 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand'

export const inputClass =
  'block min-h-11 w-full rounded-lg border border-slate-300 bg-surface px-3.5 py-2.5 text-slate-900 placeholder:text-slate-500 focus-visible:border-brand focus-visible:outline-2 focus-visible:outline-brand aria-invalid:border-red-500'

export const cardClass = 'rounded-2xl border border-line bg-surface'

const numberFmt = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 1 })

/** "12K characters" style sizes for study material. */
export function formatChars(count: number) {
  return `${numberFmt.format(count)} characters`
}

export function plural(count: number, word: string, many = `${word}s`) {
  return `${count.toLocaleString()} ${count === 1 ? word : many}`
}
