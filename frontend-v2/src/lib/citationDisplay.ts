import type { Citation } from '../types'

type CitationDisplay = {
  title: string
  provision: string
  compact: string
  raw: string
}

const SEGMENT_LABELS: Record<string, string> = {
  dieu: 'Điều',
  khoan: 'khoản',
  diem: 'điểm',
  chuong: 'Chương',
  muc: 'Mục',
}

export function citationDisplay(citation: Citation): CitationDisplay {
  const parsed = parseCitationId(citation.id)
  const title = cleanDisplayText(citation.title) || parsed?.title || citation.docId || citation.id
  const provision = cleanDisplayText(citation.provision)
  const displayProvision = provision && provision !== citation.id ? provision : parsed?.provision || provision || citation.id
  const compact = [parsed?.shortTitle, displayProvision === title ? '' : displayProvision].filter(Boolean).join(', ')

  return {
    title,
    provision: displayProvision,
    compact: compact || displayProvision || title,
    raw: citation.id,
  }
}

export function displayTextFromCitationId(id: string): Pick<CitationDisplay, 'title' | 'provision' | 'compact'> | null {
  return parseCitationId(id)
}

export function formatLegalDate(value?: string): string | null {
  if (!value) return null
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim())
  if (!match) return null

  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const valid = new Date(Date.UTC(year, month - 1, day))
  if (
    valid.getUTCFullYear() !== year ||
    valid.getUTCMonth() !== month - 1 ||
    valid.getUTCDate() !== day
  ) return null

  return `${match[3]}/${match[2]}/${match[1]}`
}

function parseCitationId(id: string): Pick<CitationDisplay, 'title' | 'provision' | 'compact'> & { shortTitle: string } | null {
  const parts = id.split('::').map((part) => part.trim()).filter(Boolean)
  if (parts.length === 0) return null

  const doc = parseDocumentId(parts[0])
  const provisionParts = parts
    .slice(1)
    .map(parseProvisionSegment)
    .filter((part): part is string => Boolean(part))

  if (!doc && provisionParts.length === 0) return null

  const title = doc?.title ?? parts[0]
  const shortTitle = doc?.shortTitle ?? parts[0]
  const provision = provisionParts.join(', ')

  return {
    title,
    shortTitle,
    provision: provision || id,
    compact: [shortTitle, provision].filter(Boolean).join(', '),
  }
}

function parseDocumentId(value: string): { title: string; shortTitle: string } | null {
  const nd = /^ND-(\d+)-(\d{4})$/i.exec(value)
  if (nd) {
    return {
      title: `Nghị định ${nd[1]}/${nd[2]}/NĐ-CP`,
      shortTitle: `NĐ ${nd[1]}/${nd[2]}`,
    }
  }

  const law = /^LAW-(.+?)-(\d{4})$/i.exec(value)
  if (law) {
    return {
      title: `Luật ${law[1].replace(/-/g, ' ')} ${law[2]}`,
      shortTitle: `Luật ${law[2]}`,
    }
  }

  return null
}

function parseProvisionSegment(segment: string): string | null {
  const match = /^(dieu|khoan|diem|chuong|muc)[_-](.+)$/i.exec(segment)
  if (!match) return /^\d+$/.test(segment) ? null : segment.replace(/_/g, ' ')

  const key = match[1].toLowerCase()
  const value = match[2].replace(/_/g, ' ')
  return `${SEGMENT_LABELS[key]} ${value}`
}

function cleanDisplayText(value?: string): string {
  return value?.trim().replace(/\s+/g, ' ') ?? ''
}
