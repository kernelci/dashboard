import qs from 'query-string';

import { type AnySchema, parseSearchWith } from '@tanstack/react-router';

import {
  type SearchParamsKeys,
  type TFilterKeys,
  zFilterNumberKeys,
} from '@/types/general';
import type {
  possibleTabs,
  TableFilter,
  TableStatusOption,
  TTreeInformation,
} from '@/types/tree/TreeDetails';

import { isStringRecord } from './utils';

// Must be a character not used in any other query parameters (e.g. '.' or '_' wouldn't work)
const KEY_FLAT_CHAR = '|';
const ARRAY_SEPARATOR = ',';
// A platform id holds the separator (`ti,am335x-bone-black`), so it has to
// travel the URL escaped or the array splits in the middle of one value.
const ESCAPED_ARRAY_SEPARATOR = '%2C';

export const isEncodedJSONArrayParam = (str: string): boolean => {
  // Regex responsible to match URI encoded (or not) array of numbers
  // in the query parameters when they where JSON stringified and not
  // query-string stringified.
  const encodedArrayRegex =
    /=(%5B|\[)\d+(?:(%2C|,)\d+)*(%5D|\])|=(%5B|\[)(%5D|\])/;
  return encodedArrayRegex.test(str);
};

export const parseSearch = (searchStr: string): AnySchema => {
  const JSONChar = '{';
  const encodeJSONChar = encodeURI(JSONChar);
  const encodeKeyFlatChar = encodeURI(KEY_FLAT_CHAR);

  if (
    ((!searchStr.includes(KEY_FLAT_CHAR) ||
      !searchStr.includes(encodeKeyFlatChar)) &&
      (searchStr.includes(JSONChar) || searchStr.includes(encodeJSONChar))) ||
    isEncodedJSONArrayParam(searchStr)
  ) {
    return { ...parseSearchWith(JSON.parse)(searchStr) };
  }

  const flattenedParsedSearch = qs.parse(searchStr, {
    arrayFormat: 'bracket-separator',
    arrayFormatSeparator: ARRAY_SEPARATOR,
    parseBooleans: true,
    types: {
      i: 'number',
      ls: 'number',
      pg: 'number',
      x: 'string[]',
      st: 'number',
      et: 'number',
      iv: 'number',
      ...diffFilterDurationQueryNumberTypes,
      ...registryFilterQueryArrayTypes,
    },
  });

  const minifiedParsedSearch = unflattenObject(
    mapRegistryFilterValues(flattenedParsedSearch, value =>
      value.split(ESCAPED_ARRAY_SEPARATOR).join(ARRAY_SEPARATOR),
    ),
    KEY_FLAT_CHAR,
  );
  const parsedSearch = unminifyParams(minifiedParsedSearch);
  return parsedSearch;
};

export const stringifySearch = (
  searchParams: Record<string, unknown>,
): string => {
  const minifiedSearchParams = minifyParams(searchParams);
  const flattenedSearchParams = flattenObject(
    minifiedSearchParams,
    KEY_FLAT_CHAR,
  );
  const stringifiedSearch = qs.stringify(
    mapRegistryFilterValues(flattenedSearchParams, value =>
      value.split(ARRAY_SEPARATOR).join(ESCAPED_ARRAY_SEPARATOR),
    ),
    {
      arrayFormat: 'bracket-separator',
      arrayFormatSeparator: ARRAY_SEPARATOR,
    },
  );
  return stringifiedSearch && `?${stringifiedSearch}`;
};

export const flattenObject = (
  obj: Record<string, unknown>,
  keySplitChar: string,
  parent = '',
  result: Record<string, boolean | number | string | number[]> = {},
): Record<string, boolean | string | number | number[]> => {
  for (const strKey in obj) {
    const key = strKey as keyof typeof obj;
    if (Object.prototype.hasOwnProperty.call(obj, key)) {
      const newKey = parent ? `${parent}${keySplitChar}${key}` : key;
      if (isStringRecord(obj[key])) {
        flattenObject(obj[key], keySplitChar, newKey, result);
      } else if (
        typeof obj[key] === 'number' ||
        typeof obj[key] === 'string' ||
        typeof obj[key] === 'boolean' ||
        Array.isArray(obj[key])
      ) {
        result[newKey] = obj[key];
      }
    }
  }
  return result;
};

export const unflattenObject = (
  obj: qs.ParsedQuery<string | number | boolean>,
  keySplitChar: string,
): Record<string, unknown> => {
  const result: Record<string, unknown> = {};
  for (const key in obj) {
    if (Object.prototype.hasOwnProperty.call(obj, key)) {
      const keys = key.split(keySplitChar);
      keys.reduce<Record<string, unknown> | number[]>((acc, part, index) => {
        if (isStringRecord(acc)) {
          if (index === keys.length - 1) {
            acc[part] = obj[key];
          } else if (!Object.prototype.hasOwnProperty.call(acc, part)) {
            acc[part] = {};
          }
          const next = acc[part];
          if (isStringRecord(next) || Array.isArray(next)) {
            return next;
          }
        }
        return acc;
      }, result);
    }
  }
  return result;
};

const generalMinifiedParams: Record<SearchParamsKeys, string> = {
  origin: 'o',
  intervalInDays: 'i',
  currentPageTab: 'p',
  tableFilter: 'tf',
  tableSort: 's',
  diffFilter: 'df',
  treeSearch: 'ts',
  listingSize: 'ls',
  page: 'pg',
  hardwareSearch: 'hs',
  labsSearch: 'lsr',
  issueSearch: 'is',
  treeInfo: 'tri',
  treeIndexes: 'x',
  treeCommits: 'c',
  startTimestampInSeconds: 'st',
  endTimestampInSeconds: 'et',
  issueVersion: 'iv',
  logOpen: 'l',
  logId: 'lid',
  treeName: 't',
  gitRepositoryUrl: 'gu',
  gitBranch: 'gb',
  gitCommitHash: 'ch',
  registryFilter: 'rf',
} as const;

const registryFilterMinifiedParams = {
  architecture: 'a',
  processor: 'p',
  platformVendor: 'pv',
  siliconVendor: 'sv',
  platform: 'pl',
  systemModule: 'sm',
  formFactor: 'ff',
  boardType: 'bt',
} as const;

const registryFilterQueryArrayTypes = Object.fromEntries(
  Object.values(registryFilterMinifiedParams).map(key => [
    `rf${KEY_FLAT_CHAR}${key}`,
    'string[]',
  ]),
) as Record<string, 'string[]'>;

const mapRegistryFilterValues = <T extends Record<string, unknown>>(
  params: T,
  map: (value: string) => string,
): T =>
  Object.fromEntries(
    Object.entries(params).map(([key, value]) => [
      key,
      key in registryFilterQueryArrayTypes && Array.isArray(value)
        ? value.map(item => (typeof item === 'string' ? map(item) : item))
        : value,
    ]),
  ) as T;

const treeInfoMinifiedParams: Record<keyof TTreeInformation, string> = {
  gitBranch: 'gb',
  gitUrl: 'gu',
  treeName: 't',
  commitName: 'c',
  headCommitHash: 'ch',
} as const;

const tableFilterMinifiedParams: Record<keyof TableFilter, string> = {
  buildsTable: 'b',
  bootsTable: 'bt',
  testsTable: 't',
} as const;

const diffFilterMinifiedParams: Record<TFilterKeys, string> = {
  origins: 'o',
  configs: 'c',
  archs: 'a',
  buildStatus: 'bs',
  compilers: 'cp',
  bootStatus: 'bts',
  testStatus: 'ts',
  testPath: 'tp',
  bootPath: 'bp',
  buildDurationMax: 'bdc',
  buildDurationMin: 'bdf',
  bootDurationMax: 'btdc',
  bootDurationMin: 'btdf',
  testDurationMax: 'tdc',
  testDurationMin: 'tdf',
  hardware: 'h',
  labs: 'l',
  trees: 't',
  buildIssue: 'bi',
  bootIssue: 'bti',
  testIssue: 'tei',
  issueCulprits: 'icu',
  issueCategories: 'ica',
  issueOptions: 'io',
  buildOrigin: 'buo',
  bootOrigin: 'boo',
  testOrigin: 'to',
  checkoutOrigins: 'co',
  buildLabs: 'bl',
  testLabs: 'tl',
} as const satisfies Record<TFilterKeys, string>;

const diffFilterDurationQueryNumberTypes = Object.fromEntries(
  zFilterNumberKeys.options.map(key => [
    `df${KEY_FLAT_CHAR}${diffFilterMinifiedParams[key]}`,
    'number',
  ]),
) as Record<string, 'number'>;

type MinifiedParams = Record<
  | SearchParamsKeys
  | TFilterKeys
  | keyof TableFilter
  | keyof TTreeInformation
  | keyof typeof registryFilterMinifiedParams,
  string
>;
type MinifiedParamsKeys = keyof MinifiedParams;
const minifiedParams: MinifiedParams = {
  ...generalMinifiedParams,
  ...treeInfoMinifiedParams,
  ...tableFilterMinifiedParams,
  ...diffFilterMinifiedParams,
  ...registryFilterMinifiedParams,
} as const;

type MinifiedValues = Record<
  (typeof possibleTabs)[number] | TableStatusOption | 'all',
  string
>;
type MinifiedValuesKeys = keyof MinifiedValues;
const minifiedValues: MinifiedValues = {
  // TableFilter values
  all: 'a',
  success: 's',
  failed: 'f',
  inconclusive: 'i',

  // CurrentPageTab values
  'global.builds': 'b',
  'global.boots': 'bt',
  'global.tests': 't',
} as const;

export const minifyParams = (
  searchParams: Record<string, unknown>,
): Record<string, unknown> => {
  const result: Record<string, unknown> = {};
  for (const key in searchParams) {
    if (Object.prototype.hasOwnProperty.call(searchParams, key)) {
      const newKey =
        key in minifiedParams ? minifiedParams[key as MinifiedParamsKeys] : key;
      if (isStringRecord(searchParams[key])) {
        result[newKey] = minifyParams(searchParams[key]);
      } else if (Array.isArray(searchParams[key])) {
        result[newKey] = (searchParams[key] as unknown[]).map(item =>
          typeof item === 'string' && item in minifiedValues
            ? minifiedValues[item as MinifiedValuesKeys]
            : item,
        );
      } else {
        const value =
          typeof searchParams[key] === 'string' &&
          searchParams[key] in minifiedValues
            ? minifiedValues[searchParams[key] as MinifiedValuesKeys]
            : searchParams[key];
        result[newKey] = value;
      }
    }
  }
  return result;
};

const generalMinifiedParamsArray = Object.entries(generalMinifiedParams).map(
  ([key, value]) => [value, key],
);
const treeInfoMinifiedParamsArray = Object.entries(treeInfoMinifiedParams).map(
  ([key, value]) => [value, key],
);
const tableFilterMinifiedParamsArray = Object.entries(
  tableFilterMinifiedParams,
).map(([key, value]) => [value, key]);
const diffFilterMinifiedParamsArray = Object.entries(
  diffFilterMinifiedParams,
).map(([key, value]) => [value, key]);
const registryFilterMinifiedParamsArray = Object.entries(
  registryFilterMinifiedParams,
).map(([key, value]) => [value, key]);
const minifiedValuesArray = Object.entries(minifiedValues).map(
  ([key, value]) => [value, key],
);

const groupedMinifiedParams = {
  general: Object.fromEntries(generalMinifiedParamsArray),
  tri: Object.fromEntries(treeInfoMinifiedParamsArray),
  tf: Object.fromEntries(tableFilterMinifiedParamsArray),
  // Multi-table sort keys reuse the tableFilter abbreviations (b, bt, t).
  s: Object.fromEntries(tableFilterMinifiedParamsArray),
  df: Object.fromEntries(diffFilterMinifiedParamsArray),
  rf: Object.fromEntries(registryFilterMinifiedParamsArray),
  value: Object.fromEntries(minifiedValuesArray),
} as const;
type GroupedMinifiedKeys = keyof typeof groupedMinifiedParams;

export const unminifyParams = (
  searchParams: Record<string, unknown>,
  group: GroupedMinifiedKeys = 'general',
): Record<string, unknown> => {
  const result: Record<string, unknown> = {};
  for (const key in searchParams) {
    if (Object.prototype.hasOwnProperty.call(searchParams, key)) {
      const newKey =
        key in groupedMinifiedParams[group]
          ? groupedMinifiedParams[group][key as GroupedMinifiedKeys]
          : key;
      if (isStringRecord(searchParams[key])) {
        result[newKey] = unminifyParams(
          searchParams[key],
          key in groupedMinifiedParams
            ? (key as GroupedMinifiedKeys)
            : 'general',
        );
      } else if (Array.isArray(searchParams[key])) {
        result[newKey] = (searchParams[key] as unknown[]).map(item =>
          typeof item === 'string' && item in groupedMinifiedParams['value']
            ? groupedMinifiedParams['value'][
                item as keyof (typeof groupedMinifiedParams)['value']
              ]
            : item,
        );
      } else {
        const value =
          typeof searchParams[key] === 'string' &&
          searchParams[key] in groupedMinifiedParams['value']
            ? groupedMinifiedParams['value'][
                searchParams[key] as GroupedMinifiedKeys
              ]
            : searchParams[key];
        result[newKey] = value;
      }
    }
  }
  return result;
};
