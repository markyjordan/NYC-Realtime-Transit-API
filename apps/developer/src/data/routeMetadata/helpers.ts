import type {
  RequestBodyField,
  ResponseField,
  RouteHeader,
  RouteParam,
  RouteRequestBody,
  RouteResponse,
} from '../routeTypes'

export const errorFields = [
  { name: 'type', type: 'string', description: 'Problem type URI.' },
  { name: 'title', type: 'string', description: 'Short summary of the error.' },
  { name: 'status', type: 'integer', description: 'HTTP status code.' },
  { name: 'detail', type: 'string', description: 'Additional explanation.' },
] as const satisfies readonly ResponseField[]

type ProblemResponseOptions = {
  status: number
  title: string
  description: string
  type: string
  detail: string
  extraFields?: readonly ResponseField[]
  extra?: Record<string, unknown>
}

export function problemResponse({
  status,
  title,
  description,
  type,
  detail,
  extraFields,
  extra,
}: ProblemResponseOptions): RouteResponse {
  const payload: Record<string, unknown> = {
    type: `https://api.nycrealtimetransitapi.dev/errors/${type}`,
    title,
    status,
    detail,
    ...extra,
  }

  return {
    status,
    title,
    description,
    fields: extraFields ? [...errorFields, ...extraFields] : errorFields,
    example: JSON.stringify(payload, null, 2),
  }
}

export function badRequestResponse(
  detail: string,
  type = 'invalid-request',
): RouteResponse {
  return problemResponse({
    status: 400,
    title: 'Bad Request',
    description: detail,
    type,
    detail,
  })
}

export function unauthorizedResponse(): RouteResponse {
  return problemResponse({
    status: 401,
    title: 'Unauthorized',
    description: 'Missing or invalid API key.',
    type: 'unauthorized',
    detail: 'Authorization header is missing or invalid.',
  })
}

export function forbiddenResponse(scope: string): RouteResponse {
  return problemResponse({
    status: 403,
    title: 'Forbidden',
    description: `API key lacks ${scope} scope.`,
    type: 'insufficient-scope',
    detail: `API key is missing required scope: ${scope}`,
  })
}

export function notFoundResponse(resource: string, id: string): RouteResponse {
  const detail = `${resource} ${id} could not be found.`
  return problemResponse({
    status: 404,
    title: 'Not Found',
    description: detail,
    type: 'not-found',
    detail,
  })
}

export function rateLimitResponse(detail: string, retryAfter: number): RouteResponse {
  return problemResponse({
    status: 429,
    title: 'Too Many Requests',
    description: detail,
    type: 'rate-limit',
    detail,
    extraFields: [
      {
        name: 'retry_after',
        type: 'integer',
        description: 'Seconds to wait before retrying.',
      },
    ],
    extra: { retry_after: retryAfter },
  })
}

export function serverErrorResponse(): RouteResponse {
  return problemResponse({
    status: 500,
    title: 'Internal Server Error',
    description: 'An unexpected server error occurred.',
    type: 'server-error',
    detail: 'An unexpected server error occurred.',
  })
}

export function bearerHeader(scope: string): RouteHeader {
  return {
    name: 'Authorization',
    required: true,
    description: `Bearer API key with ${scope} scope.`,
  }
}

export const limitParam: RouteParam = {
  name: 'limit',
  type: 'integer',
  required: false,
  description: 'Maximum items per page (1–100, default 20).',
}

export const cursorParam: RouteParam = {
  name: 'cursor',
  type: 'string',
  required: false,
  description: 'Opaque pagination cursor returned by the previous page.',
}

export function jsonBody(
  fields: readonly RequestBodyField[],
  example: string,
): RouteRequestBody {
  return {
    contentType: 'application/json',
    required: true,
    fields,
    example,
  }
}
