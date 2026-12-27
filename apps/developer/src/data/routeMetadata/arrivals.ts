import type { RouteMetadataMap, RouteParam } from '../routeTypes'
import {
  badRequestResponse,
  bearerHeader,
  forbiddenResponse,
  notFoundResponse,
  rateLimitResponse,
  serverErrorResponse,
  unauthorizedResponse,
} from './helpers'

const arrivalsReadHeader = bearerHeader('arrivals:read')

const stopIdParam: RouteParam = {
  name: 'stop_id',
  type: 'string',
  required: true,
  description: 'Stop identifier (for example, 127 for Times Sq–42 St).',
}

const routeIdParam: RouteParam = {
  name: 'route_id',
  type: 'string',
  required: true,
  description: 'Route identifier (for example, A or MTA_7).',
}

export const arrivalsRouteMetadata: RouteMetadataMap = {
  'left-endpoints-arrivals-stop': {
    title: 'Get stop arrivals',
    description:
      'Returns live arrival predictions for every subway, bus, and rail route serving a stop.',
    method: 'GET',
    path: '/v1/stops/{stop_id}/arrivals',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (15s)',
    scopes: ['arrivals:read'],
    headers: [arrivalsReadHeader],
    pathParams: [stopIdParam],
    queryParams: [
      {
        name: 'route_id',
        type: 'string',
        required: false,
        description: 'Filter predictions to a single route serving the stop.',
      },
      {
        name: 'direction',
        type: 'string',
        required: false,
        description: 'Filter by direction: northbound, southbound, eastbound, or westbound.',
      },
      {
        name: 'limit',
        type: 'integer',
        required: false,
        description: 'Maximum predictions per route (1–12, default 4).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Upcoming arrivals for the stop, ordered by predicted arrival time.',
        fields: [
          { name: 'stop.id', type: 'string', description: 'Stop identifier.' },
          { name: 'stop.name', type: 'string', description: 'Human-readable stop name.' },
          { name: 'stop.mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          {
            name: 'updated_at',
            type: 'string (date-time)',
            description: 'When the prediction feed was last refreshed.',
          },
          { name: 'arrivals[].route_id', type: 'string', description: 'Route identifier.' },
          { name: 'arrivals[].route_name', type: 'string', description: 'Route display name.' },
          {
            name: 'arrivals[].direction',
            type: 'string',
            description: 'Direction of travel for the arrival.',
          },
          { name: 'arrivals[].destination', type: 'string', description: 'Terminus of the trip.' },
          {
            name: 'arrivals[].arrival_time',
            type: 'string (date-time)',
            description: 'Predicted arrival time in ISO 8601 format.',
          },
          {
            name: 'arrivals[].minutes',
            type: 'integer',
            description: 'Minutes until the predicted arrival.',
          },
          {
            name: 'arrivals[].status',
            type: 'string',
            description: 'Prediction status: on_time, delayed, or approaching.',
          },
        ],
        example: `{
  "stop": {
    "id": "127",
    "name": "Times Sq–42 St",
    "mode": "subway"
  },
  "updated_at": "2026-12-26T15:04:00Z",
  "arrivals": [
    {
      "route_id": "A",
      "route_name": "A Eighth Avenue Express",
      "direction": "northbound",
      "destination": "Inwood–207 St",
      "arrival_time": "2026-12-26T15:06:00Z",
      "minutes": 2,
      "status": "on_time"
    },
    {
      "route_id": "7",
      "route_name": "7 Flushing Local",
      "direction": "eastbound",
      "destination": "Flushing–Main St",
      "arrival_time": "2026-12-26T15:09:00Z",
      "minutes": 5,
      "status": "on_time"
    }
  ]
}`,
      },
      badRequestResponse("Query parameter 'limit' must be between 1 and 12."),
      unauthorizedResponse(),
      forbiddenResponse('arrivals:read'),
      notFoundResponse('Stop', '127'),
      rateLimitResponse('Arrivals rate limit exceeded.', 15),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-arrivals-route': {
    title: 'Get route arrivals',
    description:
      'Returns upcoming arrivals for every active vehicle on a route, ordered by predicted stop arrival.',
    method: 'GET',
    path: '/v1/routes/{route_id}/arrivals',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (15s)',
    scopes: ['arrivals:read'],
    headers: [arrivalsReadHeader],
    pathParams: [routeIdParam],
    queryParams: [
      {
        name: 'stop_id',
        type: 'string',
        required: false,
        description: 'Only return arrivals predicted for a specific stop on the route.',
      },
      {
        name: 'direction',
        type: 'string',
        required: false,
        description: 'Filter by direction of travel.',
      },
      {
        name: 'limit',
        type: 'integer',
        required: false,
        description: 'Maximum predictions to return (1–100, default 20).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Upcoming arrivals across the route.',
        fields: [
          { name: 'route.id', type: 'string', description: 'Route identifier.' },
          { name: 'route.name', type: 'string', description: 'Route display name.' },
          { name: 'route.mode', type: 'string', description: 'Transit mode: subway, bus, or rail.' },
          {
            name: 'updated_at',
            type: 'string (date-time)',
            description: 'When the prediction feed was last refreshed.',
          },
          { name: 'arrivals[].stop_id', type: 'string', description: 'Stop identifier.' },
          { name: 'arrivals[].stop_name', type: 'string', description: 'Stop display name.' },
          {
            name: 'arrivals[].direction',
            type: 'string',
            description: 'Direction of travel for the arrival.',
          },
          {
            name: 'arrivals[].arrival_time',
            type: 'string (date-time)',
            description: 'Predicted arrival time in ISO 8601 format.',
          },
          { name: 'arrivals[].minutes', type: 'integer', description: 'Minutes until arrival.' },
          { name: 'arrivals[].vehicle_id', type: 'string', description: 'Vehicle identifier.' },
        ],
        example: `{
  "route": {
    "id": "A",
    "name": "A Eighth Avenue Express",
    "mode": "subway"
  },
  "updated_at": "2026-12-26T15:04:00Z",
  "arrivals": [
    {
      "stop_id": "127",
      "stop_name": "Times Sq–42 St",
      "direction": "northbound",
      "arrival_time": "2026-12-26T15:06:00Z",
      "minutes": 2,
      "vehicle_id": "veh_A_1042"
    },
    {
      "stop_id": "128",
      "stop_name": "50 St",
      "direction": "northbound",
      "arrival_time": "2026-12-26T15:11:00Z",
      "minutes": 7,
      "vehicle_id": "veh_A_1042"
    }
  ]
}`,
      },
      badRequestResponse("Query parameter 'direction' must be a supported direction."),
      unauthorizedResponse(),
      forbiddenResponse('arrivals:read'),
      notFoundResponse('Route', 'A'),
      rateLimitResponse('Arrivals rate limit exceeded.', 15),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-arrivals-nearby': {
    title: 'Get nearby arrivals',
    description:
      'Finds stops within a radius of a coordinate and returns their next arrivals in one response.',
    method: 'GET',
    path: '/v1/arrivals',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (15s)',
    scopes: ['arrivals:read'],
    headers: [arrivalsReadHeader],
    queryParams: [
      {
        name: 'lat',
        type: 'number',
        required: true,
        description: 'Latitude in decimal degrees (-90 to 90).',
      },
      {
        name: 'lon',
        type: 'number',
        required: true,
        description: 'Longitude in decimal degrees (-180 to 180).',
      },
      {
        name: 'radius',
        type: 'integer',
        required: false,
        description: 'Search radius in meters (100–2000, default 500).',
      },
      {
        name: 'limit',
        type: 'integer',
        required: false,
        description: 'Maximum stops to include (1–20, default 5).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Nearby stops with their next arrivals.',
        fields: [
          { name: 'origin.lat', type: 'number', description: 'Latitude used for the search.' },
          { name: 'origin.lon', type: 'number', description: 'Longitude used for the search.' },
          { name: 'radius_m', type: 'integer', description: 'Search radius in meters.' },
          { name: 'stops[].id', type: 'string', description: 'Stop identifier.' },
          { name: 'stops[].name', type: 'string', description: 'Stop display name.' },
          { name: 'stops[].mode', type: 'string', description: 'Transit mode for the stop.' },
          {
            name: 'stops[].distance_m',
            type: 'integer',
            description: 'Distance from the origin in meters.',
          },
          { name: 'stops[].arrivals[].route_id', type: 'string', description: 'Route identifier.' },
          {
            name: 'stops[].arrivals[].destination',
            type: 'string',
            description: 'Terminus of the trip.',
          },
          {
            name: 'stops[].arrivals[].minutes',
            type: 'integer',
            description: 'Minutes until the predicted arrival.',
          },
        ],
        example: `{
  "origin": {
    "lat": 40.758,
    "lon": -73.9855
  },
  "radius_m": 500,
  "stops": [
    {
      "id": "127",
      "name": "Times Sq–42 St",
      "mode": "subway",
      "distance_m": 140,
      "arrivals": [
        {
          "route_id": "A",
          "destination": "Inwood–207 St",
          "minutes": 2
        },
        {
          "route_id": "7",
          "destination": "Flushing–Main St",
          "minutes": 5
        }
      ]
    }
  ]
}`,
      },
      badRequestResponse('Coordinates must be valid numbers within latitude and longitude bounds.'),
      unauthorizedResponse(),
      forbiddenResponse('arrivals:read'),
      rateLimitResponse('Arrivals rate limit exceeded.', 15),
      serverErrorResponse(),
    ],
  },
}
