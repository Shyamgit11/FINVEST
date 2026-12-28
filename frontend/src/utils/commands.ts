export const VIEWS = [
  { code: 'DES', label: 'Company page', hint: 'company page', to: (t: string) => `/companies/${t}` },
  { code: 'FS', label: 'Financial statements', hint: 'statements', to: (t: string) => `/statements?ticker=${t}` },
  { code: 'AI', label: 'Ask the AI analyst', hint: 'ask the analyst', to: (t: string) => `/analyst?ticker=${t}` },
  { code: 'REP', label: 'Write a research note', hint: 'write a note', to: (t: string) => `/reports?new=${t}` },
]

export function parseCommand(input: string) {
  const words = input.trim().split(/\s+/)
  const code = words.length > 1 ? words.at(-1)!.toUpperCase() : ''
  const view = VIEWS.find((v) => v.code === code)
  return { term: (view ? words.slice(0, -1) : words).join(' '), view }
}
