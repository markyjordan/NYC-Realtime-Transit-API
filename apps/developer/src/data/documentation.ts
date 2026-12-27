import type { HttpMethod } from './routes'

export const API_BASE_URL = 'https://api.nycrealtimetransitapi.dev'
export const API_VERSION = 'v1'

export type NavLinkItem = {
  id: string
  label: string
  type: 'link'
}

export type NavEndpointItem = {
  id: string
  label: string
  type: 'endpoint'
  method: HttpMethod
  path: string
}

export type NavSection =
  | {
      id: string
      label: string
      kind: 'links'
      items: readonly NavLinkItem[]
    }
  | {
      id: string
      label: string
      kind: 'endpoints'
      items: readonly NavEndpointItem[]
    }

export const OVERVIEW_ITEM_ID = 'left-api-reference-overview'
export const AUTHENTICATION_ITEM_ID = 'left-api-reference-authentication'
export const DEFAULT_ACTIVE_ITEM = OVERVIEW_ITEM_ID

export const leftSidebarNavigation = [
  {
    id: 'api-reference',
    label: 'API Reference',
    kind: 'links',
    items: [
      {
        id: OVERVIEW_ITEM_ID,
        label: 'Overview',
        type: 'link',
      },
      {
        id: AUTHENTICATION_ITEM_ID,
        label: 'Authentication',
        type: 'link',
      },
    ],
  },
  {
    id: 'endpoints-arrivals',
    label: 'Arrivals',
    kind: 'endpoints',
    items: [
      {
        id: 'left-endpoints-arrivals-stop',
        label: 'Get stop arrivals',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/stops/{stop_id}/arrivals',
      },
      {
        id: 'left-endpoints-arrivals-route',
        label: 'Get route arrivals',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/routes/{route_id}/arrivals',
      },
      {
        id: 'left-endpoints-arrivals-nearby',
        label: 'Get nearby arrivals',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/arrivals',
      },
    ],
  },
  {
    id: 'endpoints-stops',
    label: 'Stops',
    kind: 'endpoints',
    items: [
      {
        id: 'left-endpoints-stops-list',
        label: 'List stops',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/stops',
      },
      {
        id: 'left-endpoints-stops-get',
        label: 'Get stop',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/stops/{stop_id}',
      },
      {
        id: 'left-endpoints-stops-search',
        label: 'Search stops',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/stops/search',
      },
    ],
  },
  {
    id: 'endpoints-routes',
    label: 'Routes',
    kind: 'endpoints',
    items: [
      {
        id: 'left-endpoints-routes-list',
        label: 'List routes',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/routes',
      },
      {
        id: 'left-endpoints-routes-get',
        label: 'Get route',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/routes/{route_id}',
      },
      {
        id: 'left-endpoints-routes-stops',
        label: 'List route stops',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/routes/{route_id}/stops',
      },
    ],
  },
  {
    id: 'endpoints-vehicles',
    label: 'Vehicles',
    kind: 'endpoints',
    items: [
      {
        id: 'left-endpoints-vehicles-list',
        label: 'List vehicles',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/vehicles',
      },
      {
        id: 'left-endpoints-vehicles-get',
        label: 'Get vehicle',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/vehicles/{vehicle_id}',
      },
    ],
  },
  {
    id: 'endpoints-alerts',
    label: 'Service Alerts',
    kind: 'endpoints',
    items: [
      {
        id: 'left-endpoints-alerts-list',
        label: 'List service alerts',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/alerts',
      },
      {
        id: 'left-endpoints-alerts-get',
        label: 'Get service alert',
        type: 'endpoint',
        method: 'GET',
        path: '/v1/alerts/{alert_id}',
      },
    ],
  },
] as const satisfies readonly NavSection[]

export const REQUEST_FORMATS = ['curl', 'json', 'wget', 'httpie'] as const

export type RequestFormat = (typeof REQUEST_FORMATS)[number]

export const FORMAT_LABELS = {
  curl: 'cURL',
  json: 'JSON',
  wget: 'Wget',
  httpie: 'HTTPie',
} as const satisfies Record<RequestFormat, string>
