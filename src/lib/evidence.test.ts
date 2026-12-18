import assert from 'node:assert/strict';
import test from 'node:test';
import type { RegistryMapProject } from '../types/domain';
import {
  buildFilteredCsv,
  capacityText,
  claimReviewCategory,
  formatCsvCell,
  neutralizeCsvValue,
  OBSERVATION_LABELS,
  observationText,
} from './evidence.ts';

function makeProject(overrides: Partial<RegistryMapProject> = {}): RegistryMapProject {
  return {
    projectStage: 'operating',
    projectStageRaw: 'operating',
    projectStageSource: 'GEM GIPT',
    projectStageSourceUrl: 'https://example.org/gem',
    recordScope: 'unit_phase',
    registryOrigin: 'gem_map',
    registryRelease: '2026-09',
    projectId: 'SGP-S-001',
    projectName: 'Sembcorp Tengeh Floating Solar Farm',
    countryCode: 'SGP',
    countryName: 'Singapore',
    technology: 'solar',
    phaseName: null,
    claimedCapacityMw: 60,
    capacityBasis: 'MWp/DC',
    claimedStatus: 'operating',
    claimedCod: '2021-07',
    expectedOperatingDate: '2021-07',
    reportedOperatingDate: '2021-07-14',
    locationText: 'Tengeh Reservoir',
    provinceStateRegion: 'West Region',
    latitude: 1.35,
    longitude: 103.64,
    coordinateAccuracy: 'site',
    sourcePrimaryUrl: 'https://example.org/source',
    sourcePrimaryType: 'official',
    sourceConfidence: null,
    dataQualityFlags: null,
    sourceAccessCheckedAt: '2026-10-05',
    sourceAccessResult: 'ok',
    claimReviewStatus: 'reviewed',
    claimCheckedAt: '2026-10-05',
    sourcePublishedAt: '2021-07-14',
    claimSources: [],
    reviewNotes: 'Reviewed claim.',
    conflicts: [],
    aliasProjectIds: [],
    paperToPowerLabel: 'observed_footprint',
    observationExtent: 'partial',
    attributionReviews: [],
    observationStatus: 'observed_footprint',
    observationReason: 'Partial attribution reviewed',
    observationSource: 'GRW',
    observationCutoff: '2024-06-30',
    methodVersion: '2.0.0',
    nonDetectionEligible: false,
    eligibilityReasons: [],
    scheduleAssessment: 'not_assessable',
    scheduleReason: 'Not assessable',
    matchReviewStatus: 'approved',
    pendingCandidateCount: 0,
    rejectedCandidateCount: 1,
    approvedMatchCount: 3,
    candidateCount: 4,
    observedCapacityMw: null,
    observedAreaHectares: 10.4361,
    observedAssetCount: 3,
    observedFirstSeenQuarter: '2021 Q1',
    matchConfidence: null,
    distanceKm: 0.2,
    gridEvidenceClass: 'not_assessed',
    gridEvidenceReason: 'Not assessed',
    gridContextScore: null,
    gridMetadataScore: null,
    maxNearbyGridVoltageKv: null,
    nearestSiteSideGridDistanceKm: null,
    directConnectedSubstationCount: null,
    directConnectedTransmissionCount: null,
    matchedAssetSiteId: 'site-1',
    matchedAssetSiteIds: ['site-1'],
    matchedAssetGeometry: null,
    matchedAssetGeometries: [],
    matchedAssetCentroidLatitude: 1.35,
    matchedAssetCentroidLongitude: 103.64,
    ...overrides,
  };
}

test('observationText formats solar footprints, wind points, and fallback labels', () => {
  assert.equal(
    observationText(makeProject()),
    '3 reviewed footprints · 10.4 ha · partial coverage',
  );
  assert.equal(
    observationText(
      makeProject({
        technology: 'wind',
        observedAssetCount: 27,
        observedAreaHectares: null,
        observationExtent: 'partial',
      }),
    ),
    '27 reviewed points · partial coverage',
  );
  assert.equal(
    observationText(
      makeProject({
        observedAssetCount: null,
        observationStatus: 'not_yet_due_at_cutoff',
      }),
    ),
    OBSERVATION_LABELS.not_yet_due_at_cutoff,
  );
});

test('claimReviewCategory classifies reviewed, provider, and pending records', () => {
  assert.equal(
    claimReviewCategory(makeProject({ claimReviewStatus: 'reviewed', registryOrigin: 'gem_map' })),
    'reviewed',
  );
  assert.equal(
    claimReviewCategory(makeProject({ claimReviewStatus: 'pending', registryOrigin: 'gem_map' })),
    'provider',
  );
  assert.equal(
    claimReviewCategory(
      makeProject({ claimReviewStatus: 'pending', registryOrigin: 'research_supplement' }),
    ),
    'pending',
  );
});

test('capacityText preserves unspecified basis and handles null capacity', () => {
  assert.equal(capacityText(makeProject({ claimedCapacityMw: null })), 'Unspecified');
  assert.equal(
    capacityText(makeProject({ claimedCapacityMw: 1250.5, capacityBasis: 'MW AC' })),
    '1,250.5 MW AC',
  );
  assert.equal(
    capacityText(makeProject({ claimedCapacityMw: 75, capacityBasis: 'unspecified' })),
    '75 MW (basis unresolved)',
  );
});

test('neutralizeCsvValue escapes leading formula characters, tabs, CR, and whitespace-prefixed formulas', () => {
  const dangerous = [
    '=SUM(A1:A2)',
    '+cmd|"/C calc"!A0',
    '-2+3',
    '@SUM(1,2)',
    '\tcmd',
    '\rcmd',
    '  =HYPERLINK("http://evil")',
    '\n+1+1',
    ' \t-1',
  ];
  for (const sample of dangerous) {
    assert.equal(neutralizeCsvValue(sample), `'${sample}`);
  }

  for (const safe of ['', 'Plain text', '  indented normal text', 'A=B', '2021-07-14']) {
    assert.equal(neutralizeCsvValue(safe), safe);
  }
});

test('formatCsvCell and buildFilteredCsv escape quotes, objects, and formulas cleanly', () => {
  assert.equal(formatCsvCell(null), '""');
  assert.equal(formatCsvCell('Solar "A"'), '"Solar ""A"""');
  assert.equal(formatCsvCell(['a', 'b']), '"[""a"",""b""]"');
  assert.equal(formatCsvCell('  =1+1'), `"'  =1+1"`);

  const csv = buildFilteredCsv([
    makeProject({
      projectId: 'ID-1',
      projectName: '\t=malicious()',
      reviewNotes: '  +cmd',
    }),
  ]);
  const [header, row] = csv.split('\r\n');
  assert.ok(header.startsWith('projectId,projectName,countryCode,'));
  assert.ok(row.includes(`"'\t=malicious()"`));
  assert.ok(row.includes(`"'  +cmd"`));
});
