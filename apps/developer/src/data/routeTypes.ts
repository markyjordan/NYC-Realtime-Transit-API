export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' | 'QUERY'

export type RouteHeader = {
  name: string
  required: boolean
  description: string
}

export type RouteParam = {
  name: string
  type: string
  required: boolean
  description: string
}

export type ResponseField = {
  name: string
  type: string
  description: string
}

export type ResponseHeader = {
  name: string
  description: string
}

export type ResponseExample = string | { language?: string; code?: string }

export type RouteResponse = {
  status: number
  title: string
  description: string
  fields?: readonly ResponseField[]
  headers?: readonly ResponseHeader[]
  example?: ResponseExample
}

export type RequestSample = {
  label: string
  language: string
  code: string
}

export type RequestBodyField = {
  name: string
  type: string
  required: boolean
  description: string
}

export type RouteRequestBody = {
  contentType?: string
  required?: boolean
  fields?: readonly RequestBodyField[]
  example?: ResponseExample
}

export type RouteMetadata = {
  title: string
  description: string
  method: HttpMethod
  path: string
  version?: string
  protected?: boolean
  rateLimited?: boolean
  cacheHint?: string
  scopes?: readonly string[]
  headers?: readonly RouteHeader[]
  pathParams?: readonly RouteParam[]
  queryParams?: readonly RouteParam[]
  requestBody?: RouteRequestBody | null
  responses?: readonly RouteResponse[]
  requestSamples?: readonly RequestSample[]
}

export type RouteMetadataMap = Record<string, RouteMetadata>
