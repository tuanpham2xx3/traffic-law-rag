type GoldCase = { id: string }

export function selectRequestedGoldCases<T extends GoldCase>(
  fixtureCases: T[],
  requestedIds: ReadonlySet<string>,
): T[] {
  if (fixtureCases.length === 0) {
    throw new Error('Gold fixture contains no cases')
  }
  if (requestedIds.size === 0) return fixtureCases

  const availableIds = new Set(fixtureCases.map(goldCase => goldCase.id))
  const missingIds = [...requestedIds].filter(id => !availableIds.has(id)).sort()
  if (missingIds.length > 0) {
    throw new Error(`PENTEST_CASE_IDS missing from fixture: ${missingIds.join(', ')}`)
  }

  return fixtureCases.filter(goldCase => requestedIds.has(goldCase.id))
}
