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

const vehiclesReadHeader = bearerHeader('vehicles:read')

const vehicleIdParam: RouteParam = {
  name: 'vehicle_id',
  type: 'string',
  required: true,
  description: 'Vehicle identifier (for example, veh_A_1042).',
}

export const vehiclesRouteMetadata: RouteMetadataMap = {
  'left-endpoints-vehicles-list': {
    title: 'List vehicles',
    description:
      'Lists live vehicle positions with their current stop, heading, and occupancy indicator.',
    method: 'GET',
    path: '/v1/vehicles',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (10s)',
    scopes: ['vehicles:read'],
    headers: [vehiclesReadHeader],
    queryParams: [
      {
        name: 'route_id',
        type: 'string',
        required: false,
        description: 'Only return vehicles currently assigned to the given route.',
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
        description: 'Maximum vehicles to return (1–200, default 50).',
      },
    ],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Live vehicle positions.',
        fields: [
          {
            name: 'updated_at',
            type: 'string (date-time)',
            description: 'When the vehicle feed was last refreshed.',
          },
          { name: 'vehicles[].id', type: 'string', description: 'Vehicle identifier.' },
          { name: 'vehicles[].route_id', type: 'string', description: 'Assigned route identifier.' },
          { name: 'vehicles[].route_name', type: 'string', description: 'Assigned route name.' },
          { name: 'vehicles[].direction', type: 'string', description: 'Direction of travel.' },
          { name: 'vehicles[].lat', type: 'number', description: 'Current latitude.' },
          { name: 'vehicles[].lon', type: 'number', description: 'Current longitude.' },
          { name: 'vehicles[].next_stop_id', type: 'string', description: 'Next stop identifier.' },
          { name: 'vehicles[].next_stop_name', type: 'string', description: 'Next stop name.' },
          {
            name: 'vehicles[].status',
            type: 'string',
            description: 'Vehicle status: in_service, layup, or delayed.',
          },
        ],
        example: `{
  "updated_at": "2026-12-26T15:04:00Z",
  "vehicles": [
    {
      "id": "veh_A_1042",
      "route_id": "A",
      "route_name": "A Eighth Avenue Express",
      "direction": "northbound",
      "lat": 40.7542,
      "lon": -73.9893,
      "next_stop_id": "127",
      "next_stop_name": "Times Sq–42 St",
      "status": "in_service"
    }
  ]
}`,
      },
      badRequestResponse("Query parameter 'mode' must be subway, bus, or rail."),
      unauthorizedResponse(),
      forbiddenResponse('vehicles:read'),
      rateLimitResponse('Vehicles rate limit exceeded.', 10),
      serverErrorResponse(),
    ],
  },
  'left-endpoints-vehicles-get': {
    title: 'Get vehicle',
    description:
      'Returns the live position and next stop information for a single vehicle.',
    method: 'GET',
    path: '/v1/vehicles/{vehicle_id}',
    version: 'v1',
    protected: true,
    rateLimited: true,
    cacheHint: 'Short-lived (10s)',
    scopes: ['vehicles:read'],
    headers: [vehiclesReadHeader],
    pathParams: [vehicleIdParam],
    requestBody: null,
    responses: [
      {
        status: 200,
        title: 'OK',
        description: 'Live vehicle details.',
        fields: [
          { name: 'id', type: 'string', description: 'Vehicle identifier.' },
          { name: 'route_id', type: 'string', description: 'Assigned route identifier.' },
          { name: 'route_name', type: 'string', description: 'Assigned route name.' },
          { name: 'direction', type: 'string', description: 'Direction of travel.' },
          { name: 'lat', type: 'number', description: 'Current latitude.' },
          { name: 'lon', type: 'number', description: 'Current longitude.' },
          { name: 'bearing', type: 'number', description: 'Heading in degrees from true north.' },
          { name: 'next_stop.id', type: 'string', description: 'Next stop identifier.' },
          { name: 'next_stop.name', type: 'string', description: 'Next stop name.' },
          {
            name: 'next_stop.eta_minutes',
            type: 'integer',
            description: 'Minutes until arrival at the next stop.',
          },
          {
            name: 'status',
            type: 'string',
            description: 'Vehicle status: in_service, layup, or delayed.',
          },
          {
            name: 'updated_at',
            type: 'string (date-time)',
            description: 'When the vehicle position was last reported.',
          },
        ],
        example: `{
  "id": "veh_A_1042",
  "route_id": "A",
  "route_name": "A Eighth Avenue Express",
  "direction": "northbound",
  "lat": 40.7542,
  "lon": -73.9893,
  "bearing": 8,
  "next_stop": {
    "id": "127",
    "name": "Times Sq–42 St",
    "eta_minutes": 1
  },
  "status": "in_service",
  "updated_at": "2026-12-26T15:04:00Z"
}`,
      },
      unauthorizedResponse(),
      forbiddenResponse('vehicles:read'),
      notFoundResponse('Vehicle', 'veh_A_1042'),
      rateLimitResponse('Vehicles rate limit exceeded.', 10),
      serverErrorResponse(),
    ],
  },
}
