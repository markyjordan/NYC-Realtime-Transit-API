import { API_BASE_URL } from './documentation'

export const SAMPLE_CURL = `curl -s "${API_BASE_URL}/v1/stops/127/arrivals" \\
  -H "Authorization: Bearer $NYC_REALTIME_TRANSIT_API_KEY" \\
  -H "Accept: application/json"`
