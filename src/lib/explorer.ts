import type {
  CountryCode,
  PaperToPowerLabel,
  ProjectStage,
  RegistryMapProject,
  Technology,
} from '../types/domain';
import { claimReviewCategory } from './evidence.ts';

export interface ExplorerFilters {
  country: CountryCode | 'all';
  tech: Technology | 'all';
  status: PaperToPowerLabel | 'all';
  stage: ProjectStage | 'all';
  claim: 'all' | 'reviewed' | 'provider' | 'pending';
  query: string;
}

export const DEFAULT_EXPLORER_FILTERS: ExplorerFilters = {
  country: 'all',
  tech: 'all',
  status: 'all',
  stage: 'all',
  claim: 'all',
  query: '',
};

export function filterProjects(
  projects: readonly RegistryMapProject[],
  filters: ExplorerFilters,
): RegistryMapProject[] {
  const needle = filters.query.trim().toLocaleLowerCase();
  return projects.filter((p) => {
    if (
      needle &&
      !`${p.projectName} ${p.countryName} ${p.phaseName ?? ''} ${p.providerSnapshot?.name ?? ''}`
        .toLocaleLowerCase()
        .includes(needle)
    ) {
      return false;
    }
    if (filters.country !== 'all' && p.countryCode !== filters.country) return false;
    if (filters.tech !== 'all' && p.technology !== filters.tech) return false;
    if (filters.stage !== 'all' && p.projectStage !== filters.stage) return false;
    if (filters.status !== 'all' && p.paperToPowerLabel !== filters.status) return false;
    if (filters.claim !== 'all' && claimReviewCategory(p) !== filters.claim) return false;
    return true;
  });
}

export function clampPage(requestedPage: number, totalCount: number, pageSize: number): number {
  const safeSize = Math.max(1, pageSize);
  const maxPage = Math.max(0, Math.ceil(totalCount / safeSize) - 1);
  return Math.min(Math.max(0, requestedPage), maxPage);
}

export function paginateProjects<T>(
  items: readonly T[],
  requestedPage: number,
  pageSize: number,
): {
  page: number;
  pageCount: number;
  startIndex: number;
  endIndex: number;
  visible: T[];
} {
  const safeSize = Math.max(1, pageSize);
  const pageCount = Math.max(1, Math.ceil(items.length / safeSize));
  const page = clampPage(requestedPage, items.length, safeSize);
  const startIndex = page * safeSize;
  const endIndex = Math.min(startIndex + safeSize, items.length);
  return {
    page,
    pageCount,
    startIndex,
    endIndex,
    visible: items.slice(startIndex, endIndex),
  };
}
