type Cell = string | number | null

/** Quotes every text cell and defuses text that a spreadsheet would run as a formula. */
export function toCsv(rows: Cell[][]): string {
  return rows.map((row) => row.map((c) => {
    if (c === null) return ''
    if (typeof c === 'number') return String(c)
    return `"${(/^[=+\-@\t\r]/.test(c) ? `'${c}` : c).replaceAll('"', '""')}"`
  }).join(',')).join('\r\n')
}

export function save(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type: `${type};charset=utf-8` }))
  const link = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
