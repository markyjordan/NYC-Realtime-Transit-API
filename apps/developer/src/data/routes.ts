import { alertsRouteMetadata } from './routeMetadata/alerts'
import { arrivalsRouteMetadata } from './routeMetadata/arrivals'
import { routesRouteMetadata } from './routeMetadata/routes'
import { stopsRouteMetadata } from './routeMetadata/stops'
import { vehiclesRouteMetadata } from './routeMetadata/vehicles'
import type { RouteMetadataMap } from './routeTypes'

export type {
  HttpMethod,
  RequestBodyField,
  RequestSample,
  ResponseExample,
  ResponseField,
  ResponseHeader,
  RouteHeader,
  RouteMetadata,
  RouteMetadataMap,
  RouteParam,
  RouteRequestBody,
  RouteResponse,
} from './routeTypes'

export const ROUTE_METADATA: RouteMetadataMap = {
  ...arrivalsRouteMetadata,
  ...stopsRouteMetadata,
  ...routesRouteMetadata,
  ...vehiclesRouteMetadata,
  ...alertsRouteMetadata,
}
