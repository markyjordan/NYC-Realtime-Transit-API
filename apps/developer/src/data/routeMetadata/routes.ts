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

const routesReadHeader = bearerHeader('routes:read')

const routeIdParam: RouteParam = {
  name: 'route_id',
  type: 'string',
  required: true,
  description: 'Route identifier (for example, A or MTA_7).',
}

export const routesRouteMetadata: RouteMetadataMap = {
  'left-endpoints-routes-list': {
    title: 'List routes',
    description:
      'Lists subway, bus, and rail routes with their display colors and active status.',
    method: 'GET',
    path: '/v1/routes',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['routes:read'],
    headers: [routesReadHeader],
    queryParams: [
      {
        name: 'mode',
        type: 'string',
        required: false,
        description: 'Filter by transit mode: subway, bus, or rail.',
      },
      limitParam,
      cursorParam,
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'A page of routes matching the filters.',
        fields: [
          { name: 'items[].id', type: 'string', description: 'Route identifier.' },
          { name: 'items[].name', type: 'string', description: 'Route display name.' },
          {
            name: 'items[].short_name',
            type: 'string',
            description: 'Short route label used on signage.',
          },
          { name: 'items[].mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          { name: 'items[].color', type: 'string', description: 'Hex color used for route bullets.' },
          {
            name: 'items[].text_color',
            type: 'string',
            description: 'Hex text color that contrasts with the route color.',
          },
          { name: 'items[].active', type: 'boolean', description: 'Whether the route is running.' },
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
      "id": "A",
      "name": "A Eighth Avenue Express",
      "short_name": "A",
      "mode": "subway",
      "color": "#1456C5",
      "text_color": "#FFFFFF",
      "active": true
    },
    {
      "id": "MTA_7",
      "name": "7 Flushing Local",
      "short_name": "7",
      "mode": "subway",
      "color": "#B933AD",
      "text_color": "#FFFFFF",
      "active": true
    }
  ],
  "limit": 20,
  "next_cursor": null
}`,
      },
      badRequestResponse("Query parameter 'mode' must be subway, bus, or rail."),
      unauthorizedResponse(),
      forbiddenResponse('routes:read'),
      rateLimitResponse('Routes rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-routes-get': {
    title: 'Get route',
    description:
      'Returns metadata for a single route, including its description and directions of travel.',
    method: 'GET',
    path: '/v1/routes/{route_id}',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['routes:read'],
    headers: [routesReadHeader],
    pathParams: [routeIdParam],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Route metadata.',
        fields: [
          { name: 'id', type: 'string', description: 'Route identifier.' },
          { name: 'name', type: 'string', description: 'Route display name.' },
          { name: 'short_name', type: 'string', description: 'Short route label used on signage.' },
          { name: 'description', type: 'string', description: 'Route description.' },
          { name: 'mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          { name: 'color', type: 'string', description: 'Hex color used for route bullets.' },
          {
            name: 'text_color',
            type: 'string',
            description: 'Hex text color that contrasts with the route color.',
          },
          { name: 'active', type: 'boolean', description: 'Whether the route is running.' },
          {
            name: 'directions[]',
            type: 'array<string>',
            description: 'Supported directions of travel.',
          },
          { name: 'stops_count', type: 'integer', description: 'Number of stops on the route.' },
        ],
        example: `{
  "id": "A",
  "name": "A Eighth Avenue Express",
  "short_name": "A",
  "description": "Express service between Inwood–207 St and Far Rockaway–Mott Av.",
  "mode": "subway",
  "color": "#1456C5",
  "text_color": "#FFFFFF",
  "active": true,
  "directions": ["northbound", "southbound"],
  "stops_count": 31
}`,
      },
      unauthorizedResponse(),
      forbiddenResponse('routes:read'),
      notFoundResponse('Route', 'A'),
      rateLimitResponse('Routes rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-routes-stops': {
    title: 'List route stops',
    description:
      'Returns the ordered stop sequence for a route, optionally filtered by direction.',
    method: 'GET',
    path: '/v1/routes/{route_id}/stops',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['routes:read'],
    headers: [routesReadHeader],
    pathParams: [routeIdParam],
    queryParams: [
      {
        name: 'direction',
        type: 'string',
        required: false,
        description: 'Filter the stop sequence by direction of travel.',
      },
      {
        name: 'limit',
        type: 'integer',
        required: false,
        description: 'Maximum stops to return (1–100, default 100).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Ordered stops for the route.',
        fields: [
          { name: 'route_id', type: 'string', description: 'Route identifier.' },
          { name: 'direction', type: 'string', description: 'Direction applied to the sequence.' },
          { name: 'stops[].id', type: 'string', description: 'Stop identifier.' },
          { name: 'stops[].name', type: 'string', description: 'Stop display name.' },
          {
            name: 'stops[].sequence',
            type: 'integer',
            description: 'Zero-based position of the stop in the direction sequence.',
          },
          {
            name: 'stops[].accessible',
            type: 'boolean',
            description: 'Whether the stop has an accessible entrance.',
          },
          { name: 'stops[].lat', type: 'number', description: 'Latitude in decimal degrees.' },
          { name: 'stops[].lon', type: 'number', description: 'Longitude in decimal degrees.' },
        ],
        example: `{
  "route_id": "A",
  "direction": "northbound",
  "stops": [
    {
      "id": "127",
      "name": "Times Sq–42 St",
      "sequence": 0,
      "accessible": true,
      "lat": 40.7553,
      "lon": -73.9871
    },
    {
      "id": "128",
      "name": "50 St",
      "sequence": 1,
      "accessible": false,
      "lat": 40.7614,
      "lon": -73.9836
    }
  ]
}`,
      },
      badRequestResponse("Query parameter 'direction' must be a supported direction."),
      unauthorizedResponse(),
      forbiddenResponse('routes:read'),
      notFoundResponse('Route', 'A'),
      rateLimitResponse('Routes rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
}
