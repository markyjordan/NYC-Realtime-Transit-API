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

const stopsReadHeader = bearerHeader('stops:read')

const stopIdParam: RouteParam = {
  name: 'stop_id',
  type: 'string',
  required: true,
  description: 'Stop identifier (for example, 127 for Times Sq–42 St).',
}

export const stopsRouteMetadata: RouteMetadataMap = {
  'left-endpoints-stops-list': {
    title: 'List stops',
    description:
      'Lists subway, bus, and rail stops with cursor pagination and optional route or mode filters.',
    method: 'GET',
    path: '/v1/stops',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['stops:read'],
    headers: [stopsReadHeader],
    queryParams: [
      {
        name: 'route_id',
        type: 'string',
        required: false,
        description: 'Only return stops served by the given route.',
      },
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
        description: 'A page of stops matching the filters.',
        fields: [
          { name: 'items[].id', type: 'string', description: 'Stop identifier.' },
          { name: 'items[].name', type: 'string', description: 'Stop display name.' },
          { name: 'items[].mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          { name: 'items[].lat', type: 'number', description: 'Latitude in decimal degrees.' },
          { name: 'items[].lon', type: 'number', description: 'Longitude in decimal degrees.' },
          {
            name: 'items[].routes[]',
            type: 'array<string>',
            description: 'Route identifiers serving the stop.',
          },
          {
            name: 'items[].accessible',
            type: 'boolean',
            description: 'Whether the stop has an accessible entrance.',
          },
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
      "id": "127",
      "name": "Times Sq–42 St",
      "mode": "subway",
      "lat": 40.7553,
      "lon": -73.9871,
      "routes": ["1", "2", "3", "7", "N", "Q", "R", "W", "S"],
      "accessible": true
    },
    {
      "id": "MTA_400001",
      "name": "5 Av / W 42 St",
      "mode": "bus",
      "lat": 40.7539,
      "lon": -73.9814,
      "routes": ["M1", "M2", "M3", "M4", "M5"],
      "accessible": true
    }
  ],
  "limit": 20,
  "next_cursor": null
}`,
      },
      badRequestResponse("Query parameter 'mode' must be subway, bus, or rail."),
      unauthorizedResponse(),
      forbiddenResponse('stops:read'),
      rateLimitResponse('Stops rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-stops-get': {
    title: 'Get stop',
    description: 'Returns metadata for a single stop, including its routes and accessibility.',
    method: 'GET',
    path: '/v1/stops/{stop_id}',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['stops:read'],
    headers: [stopsReadHeader],
    pathParams: [stopIdParam],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Stop metadata.',
        fields: [
          { name: 'id', type: 'string', description: 'Stop identifier.' },
          { name: 'name', type: 'string', description: 'Stop display name.' },
          { name: 'mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          { name: 'lat', type: 'number', description: 'Latitude in decimal degrees.' },
          { name: 'lon', type: 'number', description: 'Longitude in decimal degrees.' },
          {
            name: 'routes[]',
            type: 'array<string>',
            description: 'Route identifiers serving the stop.',
          },
          {
            name: 'accessible',
            type: 'boolean',
            description: 'Whether the stop has an accessible entrance.',
          },
          {
            name: 'transfer_ids[]',
            type: 'array<string>',
            description: 'Stops connected by an in-system transfer.',
          },
        ],
        example: `{
  "id": "127",
  "name": "Times Sq–42 St",
  "mode": "subway",
  "lat": 40.7553,
  "lon": -73.9871,
  "routes": ["1", "2", "3", "7", "N", "Q", "R", "W", "S"],
  "accessible": true,
  "transfer_ids": ["128", "723"]
}`,
      },
      unauthorizedResponse(),
      forbiddenResponse('stops:read'),
      notFoundResponse('Stop', '127'),
      rateLimitResponse('Stops rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-stops-search': {
    title: 'Search stops',
    description:
      'Searches stops by name, code, or nearby landmark and returns matching stops ranked by relevance.',
    method: 'GET',
    path: '/v1/stops/search',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Long-lived cache',
    scopes: ['stops:read'],
    headers: [stopsReadHeader],
    queryParams: [
      {
        name: 'q',
        type: 'string',
        required: true,
        description: 'Search query containing at least two characters.',
      },
      {
        name: 'mode',
        type: 'string',
        required: false,
        description: 'Filter by transit mode: subway, bus, or rail.',
      },
      {
        name: 'limit',
        type: 'integer',
        required: false,
        description: 'Maximum stops to return (1–25, default 10).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Stops matching the query, ordered by relevance.',
        fields: [
          { name: 'query', type: 'string', description: 'Query string that was executed.' },
          { name: 'items[].id', type: 'string', description: 'Stop identifier.' },
          { name: 'items[].name', type: 'string', description: 'Stop display name.' },
          { name: 'items[].mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          {
            name: 'items[].routes[]',
            type: 'array<string>',
            description: 'Route identifiers serving the stop.',
          },
          { name: 'items[].lat', type: 'number', description: 'Latitude in decimal degrees.' },
          { name: 'items[].lon', type: 'number', description: 'Longitude in decimal degrees.' },
        ],
        example: `{
  "query": "times square",
  "items": [
    {
      "id": "127",
      "name": "Times Sq–42 St",
      "mode": "subway",
      "routes": ["1", "2", "3", "7", "N", "Q", "R", "W", "S"],
      "lat": 40.7553,
      "lon": -73.9871
    }
  ]
}`,
      },
      badRequestResponse("Query parameter 'q' must contain at least two characters."),
      unauthorizedResponse(),
      forbiddenResponse('stops:read'),
      rateLimitResponse('Stops rate limit exceeded.', 60),
      serverErrorResponse(),
    ],
  },
}
