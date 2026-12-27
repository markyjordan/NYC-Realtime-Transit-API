import type { RouteMetadataMap, RouteParam } from '../routeTypes'
import {
  badRequestResponse,
  bearerHeader,
  cursorParam,
  forbiddenResponse,
  limitParam,
  notFoundResponse,
  rateLimitResponse,
  serverErrorResponse,
  unauthorizedResponse,
} from './helpers'

const alertsReadHeader = bearerHeader('alerts:read')

const alertIdParam: RouteParam = {
  name: 'alert_id',
  type: 'string',
  required: true,
  description: 'Service alert identifier (for example, alert_20261226_01).',
}

export const alertsRouteMetadata: RouteMetadataMap = {
  'left-endpoints-alerts-list': {
    title: 'List service alerts',
    description:
      'Lists current and scheduled service alerts with severity, affected routes, and active windows.',
    method: 'GET',
    path: '/v1/alerts',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (30s)',
    scopes: ['alerts:read'],
    headers: [alertsReadHeader],
    queryParams: [
      {
        name: 'route_id',
        type: 'string',
        required: false,
        description: 'Only return alerts affecting the given route.',
      },
      {
        name: 'severity',
        type: 'string',
        required: false,
        description: 'Filter by severity: minor, major, or severe.',
      },
      {
        name: 'active',
        type: 'boolean',
        required: false,
        description: 'When true, return only alerts active at the current time.',
      },
      limitParam,
      cursorParam,
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'A page of service alerts matching the filters.',
        fields: [
          { name: 'items[].id', type: 'string', description: 'Service alert identifier.' },
          {
            name: 'items[].severity',
            type: 'string',
            description: 'Alert severity: minor, major, or severe.',
          },
          { name: 'items[].title', type: 'string', description: 'Short alert headline.' },
          {
            name: 'items[].description',
            type: 'string',
            description: 'Full description of the service change.',
          },
          {
            name: 'items[].affected_routes[]',
            type: 'array<string>',
            description: 'Route identifiers affected by the alert.',
          },
          {
            name: 'items[].starts_at',
            type: 'string (date-time)',
            description: 'When the alert takes effect.',
          },
          {
            name: 'items[].ends_at',
            type: 'string (date-time)',
            description: 'When the alert ends, or null if open-ended.',
          },
          { name: 'items[].active', type: 'boolean', description: 'Whether the alert is active.' },
          { name: 'limit', type: 'integer', description: 'Page size applied to the response.' },
          {
            name: 'next_cursor',
            type: 'string | null',
            description: 'Cursor for the next page, or null.',
          },
        ],
        example: `{
  "items": [
    {
      "id": "alert_20261226_01",
      "severity": "major",
      "title": "A trains skipping 50 St",
      "description": "Northbound A trains are running express between 42 St and 59 St.",
      "affected_routes": ["A"],
      "starts_at": "2026-12-26T04:00:00Z",
      "ends_at": "2026-12-26T20:00:00Z",
      "active": true
    }
  ],
  "limit": 20,
  "next_cursor": null
}`,
      },
      badRequestResponse("Query parameter 'severity' must be minor, major, or severe."),
      unauthorizedResponse(),
      forbiddenResponse('alerts:read'),
      rateLimitResponse('Alerts rate limit exceeded.', 30),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-alerts-get': {
    title: 'Get service alert',
    description:
      'Returns a single service alert with affected routes, stops, and the active time window.',
    method: 'GET',
    path: '/v1/alerts/{alert_id}',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (30s)',
    scopes: ['alerts:read'],
    headers: [alertsReadHeader],
    pathParams: [alertIdParam],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Service alert details.',
        fields: [
          { name: 'id', type: 'string', description: 'Service alert identifier.' },
          {
            name: 'severity',
            type: 'string',
            description: 'Alert severity: minor, major, or severe.',
          },
          { name: 'title', type: 'string', description: 'Short alert headline.' },
          {
            name: 'description',
            type: 'string',
            description: 'Full description of the service change.',
          },
          {
            name: 'affected_routes[]',
            type: 'array<string>',
            description: 'Route identifiers affected by the alert.',
          },
          {
            name: 'affected_stop_ids[]',
            type: 'array<string>',
            description: 'Stop identifiers affected by the alert.',
          },
          {
            name: 'starts_at',
            type: 'string (date-time)',
            description: 'When the alert takes effect.',
          },
          {
            name: 'ends_at',
            type: 'string (date-time)',
            description: 'When the alert ends, or null if open-ended.',
          },
          { name: 'active', type: 'boolean', description: 'Whether the alert is active.' },
          {
            name: 'updated_at',
            type: 'string (date-time)',
            description: 'When the alert was last updated.',
          },
        ],
        example: `{
  "id": "alert_20261226_01",
  "severity": "major",
  "title": "A trains skipping 50 St",
  "description": "Northbound A trains are running express between 42 St and 59 St.",
  "affected_routes": ["A"],
  "affected_stop_ids": ["128"],
  "starts_at": "2026-12-26T04:00:00Z",
  "ends_at": "2026-12-26T20:00:00Z",
  "active": true,
  "updated_at": "2026-12-26T14:55:00Z"
}`,
      },
      unauthorizedResponse(),
      forbiddenResponse('alerts:read'),
      notFoundResponse('Service alert', 'alert_20261226_01'),
      rateLimitResponse('Alerts rate limit exceeded.', 30),
      serverErrorResponse(),
    ],
  },
}
