import assert from 'node:assert/strict';
import test from 'node:test';
import type { RegistryMapProject } from '../types/domain';
import {
  clampPage,
  DEFAULT_EXPLORER_FILTERS,
  filterProjects,
  paginateProjects,
} from './explorer.ts';

function stubProject(overrides: Partial<RegistryMapProject> = {}): RegistryMapProject {
  return {
    projectStage: 'operating',
    projectStageRaw: 'operating',
    projectStageSource: 'GEM GIPT',
    projectStageSourceUrl: null,
    recordScope: 'unit_phase',
    registryOrigin: 'gem_map',
    registryRelease: '2026-09',
    projectId: 'P-1',
    projectName: 'Alpha Solar',
    countryCode: 'SGP',
    countryName: 'Singapore',
    technology: 'solar',
    phaseName: 'Phase 1',
    claimedCapacityMw: 50,
    capacityBasis: 'MWp/DC',
    claimedStatus: 'operating',
    claimedCod: '2022',
    expectedOperatingDate: '2022',
    reportedOperatingDate: '2022',
    locationText: null,
    provinceStateRegion: null,
    latitude: 1.35,
    longitude: 103.64,
    coordinateAccuracy: 'site',
    sourcePrimaryUrl: null,
    sourcePrimaryType: null,
    sourceConfidence: null,
    dataQualityFlags: null,
    sourceAccessCheckedAt: null,
    sourceAccessResult: null,
    claimReviewStatus: 'pending',
    claimCheckedAt: null,
    sourcePublishedAt: null,
    claimSources: [],
    reviewNotes: '',
    conflicts: [],
    aliasProjectIds: [],
    paperToPowerLabel: 'review_pending',
    observationExtent: 'unknown',
    attributionReviews: [],
    observationStatus: 'review_pending',
    observationReason: 'Pending',
    observationSource: 'GRW',
    observationCutoff: '2024-06-30',
    methodVersion: '2.0.0',
    nonDetectionEligible: false,
    eligibilityReasons: [],
    scheduleAssessment: 'not_assessable',
    scheduleReason: '',
    matchReviewStatus: 'no_candidate',
    pendingCandidateCount: 0,
    rejectedCandidateCount: 0,
    approvedMatchCount: 0,
    candidateCount: 0,
    observedCapacityMw: null,
    observedAreaHectares: null,
    observedAssetCount: null,
    observedFirstSeenQuarter: null,
    matchConfidence: null,
    distanceKm: null,
    gridEvidenceClass: 'not_assessed',
    gridEvidenceReason: null,
    gridContextScore: null,
    gridMetadataScore: null,
    maxNearbyGridVoltageKv: null,
    nearestSiteSideGridDistanceKm: null,
    directConnectedSubstationCount: null,
    directConnectedTransmissionCount: null,
    matchedAssetSiteId: null,
    matchedAssetSiteIds: [],
    matchedAssetGeometry: null,
    matchedAssetGeometries: [],
    matchedAssetCentroidLatitude: null,
    matchedAssetCentroidLongitude: null,
    ...overrides,
  };
}

const SAMPLE_PROJECTS: RegistryMapProject[] = [
  stubProject({
    projectId: 'SGP-S-001',
    projectName: 'Tengeh Floating Solar',
    countryCode: 'SGP',
    countryName: 'Singapore',
    technology: 'solar',
    projectStage: 'operating',
    paperToPowerLabel: 'observed_footprint',
    claimReviewStatus: 'reviewed',
    registryOrigin: 'research_with_provider_link',
  }),
  stubProject({
    projectId: 'IDN-W-001',
    projectName: 'Sidrap Wind Farm',
    countryCode: 'IDN',
    countryName: 'Indonesia',
    technology: 'wind',
    projectStage: 'operating',
    paperToPowerLabel: 'observed_footprint',
    claimReviewStatus: 'reviewed',
    registryOrigin: 'research_with_provider_link',
    providerSnapshot: {
      unitId: 'U1',
      plantId: 'PL1',
      name: 'PLTB Sidrap Alias',
      phase: 'Phase I',
      capacityMw: 75,
      status: 'operating',
      startYear: '2018',
      technologyDetail: 'Onshore',
      fuel: 'wind',
      locationAccuracy: 'exact',
      url: 'https://example.org/sidrap',
      release: '2026-09',
    },
  }),
  stubProject({
    projectId: 'TLS-S-001',
    projectName: 'Manatuto Solar',
    countryCode: 'TLS',
    countryName: 'Timor-Leste',
    technology: 'solar',
    projectStage: 'announced',
    paperToPowerLabel: 'coverage_unavailable',
    claimReviewStatus: 'pending',
    registryOrigin: 'gem_map',
  }),
  stubProject({
    projectId: 'PHL-W-001',
    projectName: 'Claveria Offshore Wind',
    countryCode: 'PHL',
    countryName: 'Philippines',
    technology: 'wind',
    projectStage: 'pre-construction',
    paperToPowerLabel: 'method_not_applicable',
    claimReviewStatus: 'pending',
    registryOrigin: 'research_supplement',
  }),
];

test('filterProjects filters by country, technology, stage, observation status, and claim review', () => {
  assert.equal(filterProjects(SAMPLE_PROJECTS, DEFAULT_EXPLORER_FILTERS).length, 4);

  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, country: 'TLS' }).map(
      (p) => p.projectId,
    ),
    ['TLS-S-001'],
  );

  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, {
      ...DEFAULT_EXPLORER_FILTERS,
      tech: 'wind',
      status: 'observed_footprint',
    }).map((p) => p.projectId),
    ['IDN-W-001'],
  );

  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, claim: 'provider' }).map(
      (p) => p.projectId,
    ),
    ['TLS-S-001'],
  );

  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, claim: 'pending' }).map(
      (p) => p.projectId,
    ),
    ['PHL-W-001'],
  );

  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, {
      ...DEFAULT_EXPLORER_FILTERS,
      stage: 'operating',
      claim: 'reviewed',
    }).map((p) => p.projectId),
    ['SGP-S-001', 'IDN-W-001'],
  );
});

test('filterProjects searches project name, country, phase, and provider alias case-insensitively', () => {
  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, query: '  pltb sidrap  ' }).map(
      (p) => p.projectId,
    ),
    ['IDN-W-001'],
  );
  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, query: 'timor-leste' }).map(
      (p) => p.projectId,
    ),
    ['TLS-S-001'],
  );
  assert.deepEqual(
    filterProjects(SAMPLE_PROJECTS, { ...DEFAULT_EXPLORER_FILTERS, query: 'no-match-phrase' }),
    [],
  );
});

test('clampPage and paginateProjects bound pages cleanly for empty, partial, and overflowing indices', () => {
  assert.equal(clampPage(5, 0, 50), 0);
  assert.equal(clampPage(-2, 120, 50), 0);
  assert.equal(clampPage(99, 120, 50), 2);
  assert.equal(clampPage(1, 50, 0), 1);

  const items = Array.from({ length: 12 }, (_, idx) => idx);
  const first = paginateProjects(items, 0, 5);
  assert.equal(first.page, 0);
  assert.equal(first.pageCount, 3);
  assert.deepEqual(first.visible, [0, 1, 2, 3, 4]);

  const last = paginateProjects(items, 10, 5);
  assert.equal(last.page, 2);
  assert.equal(last.startIndex, 10);
  assert.equal(last.endIndex, 12);
  assert.deepEqual(last.visible, [10, 11]);

  const empty = paginateProjects([], 3, 10);
  assert.equal(empty.page, 0);
  assert.equal(empty.pageCount, 1);
  assert.deepEqual(empty.visible, []);
});
