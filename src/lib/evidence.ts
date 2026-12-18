import type { PaperToPowerLabel, RegistryMapProject } from '../types/domain';

const CSV_FORMULA_PREFIX = /^(?:[\t\r]|\s*[=+@-])/;

export const OBSERVATION_LABELS: Record<PaperToPowerLabel, string> = {
  observed_footprint: 'Reviewed footprint',
  not_detected_by_cutoff: 'Not detected by cutoff',
  coverage_unavailable: 'Coverage unavailable',
  method_not_applicable: 'Method not applicable',
  not_yet_due_at_cutoff: 'Not due at cutoff',
  review_pending: 'Review pending',
};

export function observationText(p: RegistryMapProject) {
  if (p.observedAssetCount !== null) {
    return `${p.observedAssetCount} reviewed ${p.technology === 'wind' ? 'points' : 'footprints'}${p.observedAreaHectares ? ` · ${p.observedAreaHectares.toFixed(1)} ha` : ''}${p.observationExtent === 'partial' ? ' · partial coverage' : ''}`;
  }
  return OBSERVATION_LABELS[p.observationStatus];
}

export function claimReviewCategory(p: RegistryMapProject): 'reviewed' | 'provider' | 'pending' {
  return p.claimReviewStatus === 'reviewed'
    ? 'reviewed'
    : p.registryOrigin === 'gem_map'
      ? 'provider'
      : 'pending';
}

export function capacityText(p: RegistryMapProject) {
  if (p.claimedCapacityMw === null) return 'Unspecified';
  return `${p.claimedCapacityMw.toLocaleString('en-US', { maximumFractionDigits: 3 })} ${p.capacityBasis === 'unspecified' ? 'MW (basis unresolved)' : p.capacityBasis}`;
}

export function neutralizeCsvValue(value: string): string {
  return CSV_FORMULA_PREFIX.test(value) ? `'${value}` : value;
}

export function formatCsvCell(value: unknown): string {
  const raw =
    value == null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
  const safe = neutralizeCsvValue(raw);
  return `"${safe.replaceAll('"', '""')}"`;
}

export function buildFilteredCsv(projects: readonly RegistryMapProject[]): string {
  const fields: (keyof RegistryMapProject)[] = ['projectId','projectName','countryCode','technology','registryOrigin','registryRelease','providerUnitId','providerPlantId','providerSnapshot','recordScope','projectStage','projectStageRaw','projectStageSource','projectStageSourceUrl','reconciliation','relatedProviderRecords','providerDiscrepancies','phaseName','claimedCapacityMw','capacityBasis','claimedStatus','expectedOperatingDate','reportedOperatingDate','claimReviewStatus','claimCheckedAt','sourcePublishedAt','sourcePrimaryUrl','sourceAccessCheckedAt','sourceAccessResult','coordinateAccuracy','observationStatus','observationExtent','observationCutoff','nonDetectionEligible','eligibilityReasons','scheduleAssessment','matchReviewStatus','candidateCount','approvedMatchCount','rejectedCandidateCount','pendingCandidateCount','observedAreaHectares','observedAssetCount','gridEvidenceClass','conflicts','reviewNotes'];
  return [
    fields.join(','),
    ...projects.map((p) => fields.map((k) => formatCsvCell(p[k])).join(',')),
  ].join('\r\n');
}

export function downloadFilteredCsv(projects: readonly RegistryMapProject[]) {
  const content = buildFilteredCsv(projects);
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'paper-to-power-filtered-evidence.csv';
  a.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
