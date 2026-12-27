import * as stylex from '@stylexjs/stylex'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import Icon from '../../components/Icon/Icon'
import MethodBadge from '../../components/MethodBadge/MethodBadge'
import {
  API_BASE_URL,
  API_VERSION,
  AUTHENTICATION_ITEM_ID,
  DEFAULT_ACTIVE_ITEM,
  FORMAT_LABELS,
  leftSidebarNavigation,
  OVERVIEW_ITEM_ID,
  REQUEST_FORMATS,
} from '../../data/documentation'
import type { NavEndpointItem, RequestFormat } from '../../data/documentation'
import { ROUTE_METADATA } from '../../data/routes'
import type { ResponseExample, RouteMetadata, RouteResponse } from '../../data/routes'
import { SAMPLE_CURL } from '../../data/samples'
import { styles } from './Documentation.styles'

const routeMetadata: Record<string, RouteMetadata> = ROUTE_METADATA
const BASE_URL = `${API_BASE_URL}/${API_VERSION}`

const KNOWN_ITEM_IDS = new Set<string>()
const GROUP_BY_ITEM = new Map<string, string>()
const ENDPOINT_BY_ID = new Map<string, NavEndpointItem>()
const ENDPOINT_SECTION_IDS: string[] = []

for (const section of leftSidebarNavigation) {
  if (section.kind === 'links') {
    for (const item of section.items) {
      KNOWN_ITEM_IDS.add(item.id)
    }
    continue
  }

  ENDPOINT_SECTION_IDS.push(section.id)
  for (const item of section.items) {
    KNOWN_ITEM_IDS.add(item.id)
    GROUP_BY_ITEM.set(item.id, section.id)
    ENDPOINT_BY_ID.set(item.id, item)
  }
}

const OVERVIEW_ENDPOINTS = (
  [
    'left-endpoints-arrivals-stop',
    'left-endpoints-routes-list',
    'left-endpoints-stops-search',
    'left-endpoints-alerts-list',
  ] as const
)
  .map((id) => ENDPOINT_BY_ID.get(id))
  .filter((item): item is NavEndpointItem => Boolean(item))

const ENDPOINT_COUNT = ENDPOINT_BY_ID.size
const ENDPOINT_SECTION_COUNT = ENDPOINT_SECTION_IDS.length

const AUTH_SCOPES = [
  { scope: 'arrivals:read', grants: 'Read live arrival predictions.' },
  { scope: 'stops:read', grants: 'Read stop metadata and search results.' },
  { scope: 'routes:read', grants: 'Read route metadata and ordered stop sequences.' },
  { scope: 'vehicles:read', grants: 'Read live vehicle positions and next-stop details.' },
  { scope: 'alerts:read', grants: 'Read active and scheduled service alerts.' },
] as const

type ResponseView = 'table' | 'json'
type StatusTone = 'success' | 'client' | 'server'

function getRouteMetadata(itemId: string): RouteMetadata | null {
  return routeMetadata[itemId] ?? null
}

function getDefaultResponseView(meta: RouteMetadata | null): ResponseView {
  const first = meta?.responses?.[0]
  if (!first) return 'table'
  return first.fields?.length ? 'table' : first.example ? 'json' : 'table'
}

function getDefaultRequestFormat(meta: RouteMetadata | null): RequestFormat {
  const labels = meta?.requestSamples?.map((sample) => sample.label.toLowerCase()) ?? []
  if (labels.includes('curl')) return 'curl'
  if (labels.includes('httpie')) return 'httpie'
  return 'curl'
}

function getStatusTone(status: number): StatusTone {
  if (!status) return 'success'
  if (status >= 500) return 'server'
  if (status >= 400) return 'client'
  return 'success'
}

function getExampleText(example: ResponseExample | undefined): string | null {
  if (!example) return null
  if (typeof example === 'string') return example
  if (typeof example.code === 'string') return example.code
  try {
    return JSON.stringify(example, null, 2)
  } catch {
    return null
  }
}

function buildRequestUrl(path: string): string {
  return (
    API_BASE_URL +
    path
      .replace(
        /:([a-zA-Z_][\w-]*)/g,
        (_match: string, param: string) => `$${param.toUpperCase()}`,
      )
      .replace(
        /\{([a-zA-Z_][\w-]*)\}/g,
        (_match: string, param: string) => `$${param.toUpperCase()}`,
      )
  )
}

function getHeaderPlaceholder(name: string): string {
  switch (name.toLowerCase()) {
    case 'authorization':
      return 'Bearer $NYC_REALTIME_TRANSIT_API_KEY'
    case 'accept':
      return 'application/json'
    case 'content-type':
      return 'application/json'
    default:
      return `$${name.toUpperCase().replace(/[^A-Z0-9]+/g, '_')}`
  }
}

function getRequestHeaders(
  meta: RouteMetadata,
  hasBody: boolean,
): Array<{ name: string; value: string }> {
  const headers: Array<{ name: string; value: string }> = []
  const seen = new Set<string>()

  const addHeader = (name: string, value: string) => {
    const key = name.toLowerCase()
    if (seen.has(key)) return
    seen.add(key)
    headers.push({ name, value })
  }

  for (const header of meta.headers ?? []) {
    if (header.required) addHeader(header.name, getHeaderPlaceholder(header.name))
  }
  if (meta.protected) addHeader('Authorization', 'Bearer $NYC_REALTIME_TRANSIT_API_KEY')
  addHeader('Accept', 'application/json')
  if (hasBody) addHeader('Content-Type', 'application/json')

  return headers
}

function getRequestBodyText(meta: RouteMetadata): string | null {
  return getExampleText(meta.requestBody?.example)
}

function getCompactJson(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text))
  } catch {
    return text.trim()
  }
}

function getResponseExampleResponse(meta: RouteMetadata | null): RouteResponse | null {
  const responses = meta?.responses ?? []
  if (!responses.length) return null
  const ok = responses.find((response) => response.status === 200)
  if (ok) return ok
  const successful = responses.filter(
    (response) => response.status >= 200 && response.status < 300,
  )
  return (
    successful.find((response) => response.example) ??
    successful[0] ??
    responses.find((response) => response.example) ??
    responses[0]
  )
}

function getRequestSample(format: RequestFormat, meta: RouteMetadata): string {
  const method = meta.method
  const url = buildRequestUrl(meta.path)
  const rawBody = getRequestBodyText(meta)
  const compactBody = rawBody === null ? null : getCompactJson(rawBody)
  const headers = getRequestHeaders(meta, rawBody !== null)

  if (format === 'curl') {
    const parts = ['curl -s']
    if (method !== 'GET') parts.push(`-X ${method}`)
    for (const header of headers) {
      parts.push(`-H "${header.name}: ${header.value}"`)
    }
    if (compactBody !== null) {
      parts.push(`--data-raw '${compactBody.replace(/'/g, "'\\''")}'`)
    }
    parts.push(`"${url}"`)
    return parts
      .map(
        (part, index) =>
          (index === 0 ? part : `  ${part}`) + (index < parts.length - 1 ? ' \\' : ''),
      )
      .join('\n')
  }

  if (format === 'wget') {
    const parts = ['wget -qO-']
    if (method !== 'GET') parts.push(`--method=${method}`)
    for (const header of headers) {
      parts.push(`--header="${header.name}: ${header.value}"`)
    }
    if (compactBody !== null) {
      const escaped = compactBody.replace(/'/g, "'\\''")
      parts.push(`--body-data='${escaped}'`)
    }
    parts.push(`"${url}"`)
    return parts
      .map(
        (part, index) =>
          (index === 0 ? part : `  ${part}`) + (index < parts.length - 1 ? ' \\' : ''),
      )
      .join('\n')
  }

  if (format === 'httpie') {
    const commandParts = [`http ${method} "${url}"`]
    for (const header of headers) {
      commandParts.push(`  ${header.name}:"${header.value}"`)
    }
    const httpieCommand = commandParts
      .map((part, index) => part + (index < commandParts.length - 1 ? ' \\' : ''))
      .join('\n')
    if (compactBody === null) return httpieCommand
    return `echo '${compactBody.replace(/'/g, "'\\''")}' | ${httpieCommand}`
  }

  const headerRecord: Record<string, string> = {}
  for (const header of headers) {
    headerRecord[header.name] = header.value
  }
  const payload: {
    method: string
    url: string
    headers: Record<string, string>
    body?: unknown
  } = { method, url, headers: headerRecord }
  if (rawBody !== null) {
    try {
      payload.body = JSON.parse(rawBody)
    } catch {
      payload.body = rawBody
    }
  }
  return JSON.stringify(payload, null, 2)
}

function useCopyFeedback(): readonly [boolean, () => void] {
  const [copied, setCopied] = useState(false)
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    return () => {
      if (timeoutRef.current !== null) {
        clearTimeout(timeoutRef.current)
      }
    }
  }, [])

  const showCopied = () => {
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current)
    }
    setCopied(true)
    timeoutRef.current = setTimeout(() => {
      setCopied(false)
      timeoutRef.current = null
    }, 1000)
  }

  return [copied, showCopied] as const
}

async function writeClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

function CodeLines({ code }: { code: string }) {
  return (
    <>
      {code.split('\n').map((line, index) => (
        <span key={index} {...stylex.props(styles.codeLine)}>
          <span {...stylex.props(styles.codeLineNumber)} aria-hidden="true">
            {index + 1}
          </span>
          {line || ' '}
        </span>
      ))}
    </>
  )
}

function Documentation() {
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedItem = searchParams.get('endpoint')
  const activeItem =
    requestedItem && KNOWN_ITEM_IDS.has(requestedItem) ? requestedItem : DEFAULT_ACTIVE_ITEM

  const [expandedSections, setExpandedSections] = useState(() => new Set(ENDPOINT_SECTION_IDS))
  const [selectedStatus, setSelectedStatus] = useState<number | null>(
    () => getRouteMetadata(activeItem)?.responses?.[0]?.status ?? null,
  )
  const [responseView, setResponseView] = useState<ResponseView>(() =>
    getDefaultResponseView(getRouteMetadata(activeItem)),
  )
  const [requestFormat, setRequestFormat] = useState<RequestFormat>(() =>
    getDefaultRequestFormat(getRouteMetadata(activeItem)),
  )
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const mainContentRef = useRef<HTMLDivElement>(null)
  const rightSidebarRef = useRef<HTMLDivElement>(null)

  const [endpointCopied, showEndpointCopied] = useCopyFeedback()
  const [requestCopied, showRequestCopied] = useCopyFeedback()
  const [responseCopied, showResponseCopied] = useCopyFeedback()
  const [responseJsonCopied, showResponseJsonCopied] = useCopyFeedback()
  const [overviewCopied, showOverviewCopied] = useCopyFeedback()
  const [authCopied, showAuthCopied] = useCopyFeedback()
  const [baseUrlCopied, showBaseUrlCopied] = useCopyFeedback()

  const isOverview = activeItem === OVERVIEW_ITEM_ID
  const isAuthentication = activeItem === AUTHENTICATION_ITEM_ID
  const selectedRouteMeta = getRouteMetadata(activeItem)

  const [previousActiveItem, setPreviousActiveItem] = useState(activeItem)
  if (previousActiveItem !== activeItem) {
    setPreviousActiveItem(activeItem)
    const meta = getRouteMetadata(activeItem)
    setSelectedStatus(meta?.responses?.[0]?.status ?? null)
    setResponseView(getDefaultResponseView(meta))
    setRequestFormat(getDefaultRequestFormat(meta))
    const sectionId = GROUP_BY_ITEM.get(activeItem)
    if (sectionId) {
      setExpandedSections((previous) => {
        if (previous.has(sectionId)) return previous
        const next = new Set(previous)
        next.add(sectionId)
        return next
      })
    }
  }

  useEffect(() => {
    mainContentRef.current?.scrollTo({ top: 0 })
    rightSidebarRef.current?.scrollTo({ top: 0 })
  }, [activeItem])

  useEffect(() => {
    if (!mobileNavOpen) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileNavOpen(false)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [mobileNavOpen])

  useEffect(() => {
    const mediaQuery = window.matchMedia('(min-width: 1101px)')
    const handleChange = () => {
      if (mediaQuery.matches) {
        setMobileNavOpen(false)
      }
    }
    mediaQuery.addEventListener('change', handleChange)
    return () => mediaQuery.removeEventListener('change', handleChange)
  }, [])

  const selectedResponse =
    selectedRouteMeta?.responses?.find((response) => response.status === selectedStatus) ??
    selectedRouteMeta?.responses?.[0] ??
    null

  const scopes = selectedRouteMeta?.scopes ?? null
  const headers = selectedRouteMeta?.headers?.length ? selectedRouteMeta.headers : null
  const pathParams = selectedRouteMeta?.pathParams?.length ? selectedRouteMeta.pathParams : null
  const queryParams = selectedRouteMeta?.queryParams?.length ? selectedRouteMeta.queryParams : null
  const requestBody = selectedRouteMeta?.requestBody ?? null
  const requestBodyFields = requestBody?.fields?.length ? requestBody.fields : null
  const requestBodyExample = getExampleText(requestBody?.example)
  const hasScopes = scopes !== null
  const hasHeaders = headers !== null
  const hasPathParams = pathParams !== null
  const hasQueryParams = queryParams !== null
  const hasRequestBody = requestBodyFields !== null || requestBodyExample !== null
  const hasRequestDetails =
    hasScopes || hasHeaders || hasPathParams || hasQueryParams || hasRequestBody
  const showRequestSection = hasRequestDetails

  const selectedFields = selectedResponse?.fields?.length ? selectedResponse.fields : null
  const selectedResponseHeaders = selectedResponse?.headers?.length
    ? selectedResponse.headers
    : null
  const selectedExample = getExampleText(selectedResponse?.example)
  const hasFields = selectedFields !== null
  const hasExample = selectedExample !== null
  const showResponseToggle = hasFields && hasExample
  const activeResponseView: 'table' | 'json' | 'none' = showResponseToggle
    ? responseView
    : hasFields
      ? 'table'
      : hasExample
        ? 'json'
        : 'none'

  const responseExampleResponse = getResponseExampleResponse(selectedRouteMeta)
  const responseExampleCode =
    getExampleText(responseExampleResponse?.example) ??
    (responseExampleResponse
      ? `// ${responseExampleResponse.status} ${responseExampleResponse.title} has no response body.`
      : '// No response example available.')
  const responseExampleLabel = responseExampleResponse
    ? `${responseExampleResponse.status} ${responseExampleResponse.title}`
    : 'Response'
  const requestFormatCode = selectedRouteMeta
    ? getRequestSample(requestFormat, selectedRouteMeta)
    : ''

  const copyAnnouncement = baseUrlCopied
    ? 'Base URL copied to clipboard'
    : overviewCopied
      ? 'Quick start example copied to clipboard'
      : authCopied
        ? 'Authentication example copied to clipboard'
        : endpointCopied
          ? 'Endpoint copied to clipboard'
          : requestCopied
            ? 'Request example copied to clipboard'
            : responseCopied
              ? 'Response example copied to clipboard'
              : responseJsonCopied
                ? 'Response JSON copied to clipboard'
                : ''

  const handleSelect = (itemId: string) => {
    setMobileNavOpen(false)
    setSearchParams((previous) => {
      const next = new URLSearchParams(previous)
      next.set('endpoint', itemId)
      return next
    })
  }

  const toggleSection = (sectionId: string) => {
    setExpandedSections((previous) => {
      const next = new Set(previous)
      if (next.has(sectionId)) {
        next.delete(sectionId)
      } else {
        next.add(sectionId)
      }
      return next
    })
  }

  const handleStatusSelect = (response: RouteResponse) => {
    setSelectedStatus(response.status)
    setResponseView(response.fields?.length ? 'table' : response.example ? 'json' : 'table')
  }

  const handleCopyEndpoint = async () => {
    if (!selectedRouteMeta) return
    const copied = await writeClipboard(`${selectedRouteMeta.method} ${selectedRouteMeta.path}`)
    if (copied) showEndpointCopied()
  }

  const handleCopyRequestSample = async () => {
    const copied = await writeClipboard(requestFormatCode)
    if (copied) showRequestCopied()
  }

  const handleCopyResponseSample = async () => {
    const copied = await writeClipboard(responseExampleCode)
    if (copied) showResponseCopied()
  }

  const handleCopyResponseJson = async () => {
    if (selectedExample === null) return
    const copied = await writeClipboard(selectedExample)
    if (copied) showResponseJsonCopied()
  }

  const handleCopyOverview = async () => {
    const copied = await writeClipboard(SAMPLE_CURL)
    if (copied) showOverviewCopied()
  }

  const handleCopyAuthentication = async () => {
    const copied = await writeClipboard(SAMPLE_CURL)
    if (copied) showAuthCopied()
  }

  const handleCopyBaseUrl = async () => {
    const copied = await writeClipboard(BASE_URL)
    if (copied) showBaseUrlCopied()
  }

  const mobileNavLabel = isOverview
    ? 'Overview'
    : isAuthentication
      ? 'Authentication'
      : selectedRouteMeta
        ? `${selectedRouteMeta.method} ${selectedRouteMeta.path}`
        : 'Documentation'

  return (
    <div {...stylex.props(styles.documentationWrapper)}>
      <span role="status" aria-live="polite" {...stylex.props(styles.srOnly)}>
        {copyAnnouncement}
      </span>

      <div {...stylex.props(styles.mobileNavBar)}>
        <button
          type="button"
          aria-expanded={mobileNavOpen}
          aria-controls="docs-sidebar"
          onClick={() => setMobileNavOpen(true)}
          {...stylex.props(styles.mobileNavButton, styles.mobileNavButtonHoverable)}
        >
          <Icon name="menu" style={styles.mobileMenuIcon} />
          API Reference
        </button>
        <span {...stylex.props(styles.mobileNavCurrent)}>{mobileNavLabel}</span>
      </div>

      {mobileNavOpen ? (
        <button
          type="button"
          aria-label="Close API navigation"
          onClick={() => setMobileNavOpen(false)}
          {...stylex.props(styles.mobileBackdrop)}
        />
      ) : null}

      <div {...stylex.props(styles.documentation)}>
        <aside
          id="docs-sidebar"
          aria-label="API reference navigation"
          {...stylex.props(styles.leftSidebar, mobileNavOpen && styles.leftSidebarOpen)}
        >
          <div {...stylex.props(styles.leftSidebarContent)}>
            {leftSidebarNavigation.map((section) => {
              if (section.kind === 'links') {
                return (
                  <div key={section.id} {...stylex.props(styles.leftSidebarSection)}>
                    <div {...stylex.props(styles.leftSidebarTopHeader)}>
                      <span {...stylex.props(styles.leftSidebarTitle)}>{section.label}</span>
                      <button
                        type="button"
                        aria-label="Close API navigation"
                        onClick={() => setMobileNavOpen(false)}
                        {...stylex.props(styles.leftSidebarClose)}
                      >
                        <Icon name="close" style={styles.leftSidebarCloseIcon} />
                      </button>
                    </div>
                    <nav
                      {...stylex.props(styles.leftSidebarNavGroup)}
                      aria-label={`${section.label} navigation`}
                    >
                      {section.items.map((item) => {
                        const isActive = activeItem === item.id
                        return (
                          <button
                            key={item.id}
                            type="button"
                            aria-current={isActive ? 'true' : undefined}
                            {...stylex.props(
                              styles.leftSidebarLink,
                              !isActive && styles.leftSidebarLinkHoverable,
                              isActive && styles.leftSidebarLinkActive,
                            )}
                            onClick={() => handleSelect(item.id)}
                          >
                            {item.label}
                          </button>
                        )
                      })}
                    </nav>
                  </div>
                )
              }

              const isExpanded = expandedSections.has(section.id)

              return (
                <div key={section.id} {...stylex.props(styles.leftSidebarSection)}>
                  <button
                    type="button"
                    {...stylex.props(
                      styles.leftSidebarSectionTrigger,
                      !isExpanded && styles.leftSidebarSectionTriggerHoverable,
                      isExpanded && styles.leftSidebarSectionTriggerExpanded,
                    )}
                    onClick={() => toggleSection(section.id)}
                    aria-expanded={isExpanded}
                    aria-controls={`${section.id}-list`}
                  >
                    <span>{section.label}</span>
                    <svg
                      {...stylex.props(
                        styles.leftSidebarCaret,
                        isExpanded && styles.leftSidebarCaretExpanded,
                      )}
                      aria-hidden="true"
                      viewBox="0 0 12 12"
                    >
                      <polyline
                        points="3 2 7 6 3 10"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </button>

                  {isExpanded ? (
                    <div
                      id={`${section.id}-list`}
                      role="group"
                      aria-label={`${section.label} endpoints`}
                      {...stylex.props(styles.leftSidebarEndpointList)}
                    >
                      {section.items.map((item) => {
                        const isActive = activeItem === item.id
                        return (
                          <button
                            key={item.id}
                            type="button"
                            aria-current={isActive ? 'true' : undefined}
                            title={`${item.method} ${item.path}`}
                            {...stylex.props(
                              styles.leftSidebarEndpointItem,
                              !isActive && styles.leftSidebarEndpointItemHoverable,
                              isActive && styles.leftSidebarEndpointItemActive,
                            )}
                            onClick={() => handleSelect(item.id)}
                          >
                            <MethodBadge
                              method={item.method}
                              size="sm"
                              shortLabel
                              style={styles.leftSidebarMethodBadge}
                            />
                            <span {...stylex.props(styles.leftSidebarEndpointItemLabel)}>
                              {item.label}
                            </span>
                          </button>
                        )
                      })}
                    </div>
                  ) : null}
                </div>
              )
            })}
          </div>
        </aside>

        <div {...stylex.props(styles.mainContent)} ref={mainContentRef}>
          {isOverview ? (
            <article {...stylex.props(styles.overviewArticle)}>
              <header {...stylex.props(styles.overviewHero)}>
                <div {...stylex.props(styles.overviewHeroStripe)} aria-hidden="true" />
                <div {...stylex.props(styles.overviewHeroGlow)} aria-hidden="true" />
                <div {...stylex.props(styles.overviewHeroContent)}>
                  <div {...stylex.props(styles.overviewEyebrow)}>API Reference · v1</div>
                  <h1 {...stylex.props(styles.overviewTitle)}>NYC Realtime Transit API</h1>
                  <p {...stylex.props(styles.overviewSubtitle)}>
                    Real-time arrivals, routes, stops, vehicles, and service alerts for New York
                    City&apos;s subway, bus, and rail networks.
                  </p>
                  <div {...stylex.props(styles.overviewStats)}>
                    <span {...stylex.props(styles.overviewStat)}>{ENDPOINT_COUNT} endpoints</span>
                    <span {...stylex.props(styles.overviewStat)}>
                      {ENDPOINT_SECTION_COUNT} resource groups
                    </span>
                    <span {...stylex.props(styles.overviewStat)}>OpenAPI 3.1</span>
                  </div>
                  <div {...stylex.props(styles.baseUrlRow)}>
                    <span {...stylex.props(styles.baseUrlLabel)}>Base URL</span>
                    <code {...stylex.props(styles.overviewBaseUrl)}>{BASE_URL}</code>
                    <button
                      type="button"
                      {...stylex.props(
                        styles.heroIconButton,
                        styles.heroIconButtonHoverable,
                        baseUrlCopied && styles.heroIconButtonCopied,
                      )}
                      aria-label={baseUrlCopied ? 'Base URL copied' : 'Copy base URL'}
                      title="Copy base URL"
                      onClick={handleCopyBaseUrl}
                    >
                      <Icon
                        name={baseUrlCopied ? 'check' : 'content_copy'}
                        style={styles.baseUrlCopyIcon}
                      />
                    </button>
                  </div>
                </div>
              </header>

              <section>
                <div {...stylex.props(styles.openApiShowcase)}>
                  <div {...stylex.props(styles.openApiCopy)}>
                    <span {...stylex.props(styles.openApiKicker)}>OpenAPI 3.1</span>
                    <h2 {...stylex.props(styles.openApiTitle)}>Built for OpenAPI</h2>
                    <p {...stylex.props(styles.openApiText)}>
                      Your spec is the source of truth. Push a change and your docs regenerate. No
                      manual updates, no drift.
                    </p>
                  </div>
                  <div {...stylex.props(styles.openApiFlow)} aria-hidden="true">
                    <div {...stylex.props(styles.openApiFlowStep)}>
                      <span {...stylex.props(styles.openApiFlowDotSpec)} />
                      <div>
                        <div {...stylex.props(styles.openApiFlowLabel)}>openapi.yaml</div>
                        <div {...stylex.props(styles.openApiFlowMeta)}>source of truth</div>
                      </div>
                    </div>
                    <span {...stylex.props(styles.openApiFlowArrow)}>→</span>
                    <div {...stylex.props(styles.openApiFlowStep)}>
                      <span {...stylex.props(styles.openApiFlowDotDocs)} />
                      <div>
                        <div {...stylex.props(styles.openApiFlowLabel)}>Reference docs</div>
                        <div {...stylex.props(styles.openApiFlowMeta)}>auto-regenerated</div>
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              <section>
                <h2 {...stylex.props(styles.overviewSectionTitle)}>Popular endpoints</h2>
                <div {...stylex.props(styles.overviewGrid)}>
                  {OVERVIEW_ENDPOINTS.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelect(item.id)}
                      {...stylex.props(styles.overviewCard, styles.overviewCardHoverable)}
                    >
                      <span {...stylex.props(styles.overviewCardTop)}>
                        <MethodBadge method={item.method} size="sm" />
                        <span {...stylex.props(styles.overviewCardLabel)}>{item.label}</span>
                        <span {...stylex.props(styles.overviewCardArrow)} aria-hidden="true">
                          →
                        </span>
                      </span>
                      <span {...stylex.props(styles.overviewCardPath)}>{item.path}</span>
                    </button>
                  ))}
                </div>
              </section>

              <section>
                <h2 {...stylex.props(styles.overviewSectionTitle)}>Authentication</h2>
                <div {...stylex.props(styles.overviewNote)}>
                  <p {...stylex.props(styles.overviewNoteText)}>
                    Protected endpoints use a bearer API key in the Authorization header. Create a
                    key, then copy any request sample from the examples panel.
                  </p>
                  <div {...stylex.props(styles.overviewActions)}>
                    <Link to="/get-started" {...stylex.props(styles.overviewPrimaryLink)}>
                      Get API credentials
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleSelect(AUTHENTICATION_ITEM_ID)}
                      {...stylex.props(
                        styles.overviewSecondaryButton,
                        styles.overviewSecondaryButtonHoverable,
                      )}
                    >
                      Read authentication guide
                    </button>
                  </div>
                </div>
              </section>
            </article>
          ) : isAuthentication ? (
            <article {...stylex.props(styles.endpointArticle)}>
              <header {...stylex.props(styles.endpointHeader)}>
                <div {...stylex.props(styles.articleEyebrow)}>API Reference</div>
                <h1 {...stylex.props(styles.endpointTitle)}>Authentication</h1>
                <div {...stylex.props(styles.endpointBadges, styles.blockGap)}>
                  <span {...stylex.props(styles.badge)}>Bearer token</span>
                  <span {...stylex.props(styles.badge)}>API keys</span>
                  <span {...stylex.props(styles.badge)}>HTTPS required</span>
                </div>
                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />
                <p {...stylex.props(styles.endpointSummary, styles.afterDivider)}>
                  Every NYC Realtime Transit API request is authenticated with an API key. Send the key in
                  the Authorization header as a Bearer token on each request.
                </p>
              </header>

              <section {...stylex.props(styles.endpointSection)}>
                <h2 {...stylex.props(styles.sectionTitle)}>API keys</h2>
                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />
                <p {...stylex.props(styles.endpointSummary, styles.afterDivider)}>
                  Create an API key from the Get Started page, store it in an environment variable,
                  and keep it out of client-side code.
                </p>
                <ol {...stylex.props(styles.authSteps)}>
                  <li {...stylex.props(styles.authStep)}>
                    Create an account or sign in on the Get Started page.
                  </li>
                  <li {...stylex.props(styles.authStep)}>
                    Generate an API key for your project.
                  </li>
                  <li {...stylex.props(styles.authStep)}>
                    Send the key as{' '}
                    <code {...stylex.props(styles.scopeCode)}>Authorization: Bearer …</code>
                  </li>
                </ol>
                <div {...stylex.props(styles.overviewNote, styles.sectionGap)}>
                  <p {...stylex.props(styles.overviewNoteText)}>
                    Keys are shown once when created. Rotate a key immediately if it is exposed.
                  </p>
                  <Link to="/get-started" {...stylex.props(styles.overviewLink)}>
                    Get API credentials →
                  </Link>
                </div>
                <div {...stylex.props(styles.codeExample, styles.sectionGap)}>
                  <div {...stylex.props(styles.codeHeader)}>
                    <span {...stylex.props(styles.codeHeaderLabel)}>Authorization header</span>
                  </div>
                  <pre {...stylex.props(styles.codePre)}>
                    <code {...stylex.props(styles.codeBlock)}>
                      <CodeLines code="Authorization: Bearer $NYC_REALTIME_TRANSIT_API_KEY" />
                    </code>
                  </pre>
                </div>
              </section>

              <section {...stylex.props(styles.endpointSection)}>
                <h2 {...stylex.props(styles.sectionTitle)}>Scopes</h2>
                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />
                <p {...stylex.props(styles.endpointSummary, styles.afterDivider)}>
                  Each key grants read access to the transit resources it was created for.
                </p>
                <div {...stylex.props(styles.tableScroll, styles.blockGap)}>
                  <table {...stylex.props(styles.paramTable)}>
                    <thead {...stylex.props(styles.paramTableHead)}>
                      <tr>
                        <th {...stylex.props(styles.tableCell)}>Scope</th>
                        <th {...stylex.props(styles.tableCell)}>Grants</th>
                      </tr>
                    </thead>
                    <tbody>
                      {AUTH_SCOPES.map((item) => (
                        <tr key={item.scope}>
                          <td {...stylex.props(styles.tableCell)}>
                            <code>{item.scope}</code>
                          </td>
                          <td {...stylex.props(styles.tableCell)}>{item.grants}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section {...stylex.props(styles.endpointSection)}>
                <h2 {...stylex.props(styles.sectionTitle)}>Errors</h2>
                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />
                <p {...stylex.props(styles.endpointSummary, styles.afterDivider)}>
                  Authentication failures return a Problem Details response with a stable type URI.
                </p>
                <div {...stylex.props(styles.tableScroll, styles.blockGap)}>
                  <table {...stylex.props(styles.paramTable)}>
                    <thead {...stylex.props(styles.paramTableHead)}>
                      <tr>
                        <th {...stylex.props(styles.tableCell)}>Status</th>
                        <th {...stylex.props(styles.tableCell)}>Meaning</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td {...stylex.props(styles.tableCell)}>401 Unauthorized</td>
                        <td {...stylex.props(styles.tableCell)}>
                          The Authorization header is missing or invalid.
                        </td>
                      </tr>
                      <tr>
                        <td {...stylex.props(styles.tableCell)}>403 Forbidden</td>
                        <td {...stylex.props(styles.tableCell)}>
                          The API key is missing the scope required by the endpoint.
                        </td>
                      </tr>
                      <tr>
                        <td {...stylex.props(styles.tableCell)}>429 Too Many Requests</td>
                        <td {...stylex.props(styles.tableCell)}>
                          The rate limit was exceeded; wait for the retry window.
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </section>
            </article>
          ) : selectedRouteMeta ? (
            <article {...stylex.props(styles.endpointArticle)}>
              <header {...stylex.props(styles.endpointHeader)}>
                <div {...stylex.props(styles.articleEyebrow)}>API Reference</div>
                <h1 {...stylex.props(styles.endpointTitle)}>{selectedRouteMeta.title}</h1>

                <div {...stylex.props(styles.endpointBadges, styles.blockGap)}>
                  {selectedRouteMeta.version ? (
                    <span {...stylex.props(styles.badge)}>{selectedRouteMeta.version}</span>
                  ) : null}
                  <span
                    {...stylex.props(
                      styles.badge,
                      selectedRouteMeta.protected
                        ? styles.protectionBadgeProtected
                        : styles.protectionBadgePublic,
                    )}
                  >
                    {selectedRouteMeta.protected ? 'Protected' : 'Public'}
                  </span>
                  {selectedRouteMeta.rateLimited ? (
                    <span {...stylex.props(styles.badge)}>Rate limited</span>
                  ) : null}
                  {selectedRouteMeta.cacheHint ? (
                    <span {...stylex.props(styles.badge)}>{selectedRouteMeta.cacheHint}</span>
                  ) : null}
                </div>

                <code {...stylex.props(styles.endpointPath, styles.blockGap)}>
                  <MethodBadge
                    method={selectedRouteMeta.method}
                    size="sm"
                    style={styles.endpointMethodBadge}
                  />
                  <span {...stylex.props(styles.endpointPathText)}>
                    {selectedRouteMeta.path}
                  </span>
                  <button
                    type="button"
                    {...stylex.props(
                      styles.iconButton,
                      styles.iconButtonHoverable,
                      endpointCopied && styles.iconButtonCopied,
                    )}
                    aria-label={endpointCopied ? 'Endpoint copied' : 'Copy endpoint'}
                    title="Copy endpoint"
                    onClick={handleCopyEndpoint}
                  >
                    <Icon
                      name={endpointCopied ? 'check' : 'content_copy'}
                      style={styles.endpointCopyIcon}
                    />
                  </button>
                </code>

                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />

                <p {...stylex.props(styles.endpointSummary, styles.afterDivider)}>
                  {selectedRouteMeta.description}
                </p>
              </header>

              {showRequestSection ? (
                <section {...stylex.props(styles.endpointSection)}>
                  <h2 {...stylex.props(styles.sectionTitle)}>Request</h2>
                  <div
                    {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                    aria-hidden="true"
                  />

                  {scopes !== null ? (
                    <div {...stylex.props(styles.requestBlock, styles.afterDivider)}>
                      <h3 {...stylex.props(styles.requestBlockTitle)}>Scopes</h3>
                      <ul {...stylex.props(styles.scopeList)}>
                        {scopes.length ? (
                          scopes.map((scope) => (
                            <li key={scope}>
                              <code {...stylex.props(styles.scopeCode)}>{scope}</code>
                            </li>
                          ))
                        ) : (
                          <li>None</li>
                        )}
                      </ul>
                    </div>
                  ) : null}

                  {headers !== null ? (
                    <div
                      {...stylex.props(
                        styles.requestBlock,
                        hasScopes ? styles.sectionGap : styles.afterDivider,
                      )}
                    >
                      <h3 {...stylex.props(styles.requestBlockTitle)}>Headers</h3>
                      <div {...stylex.props(styles.tableScroll)}>
                        <table {...stylex.props(styles.paramTable)}>
                          <thead {...stylex.props(styles.paramTableHead)}>
                            <tr>
                              <th {...stylex.props(styles.tableCell)}>Name</th>
                              <th {...stylex.props(styles.tableCell)}>Required</th>
                              <th {...stylex.props(styles.tableCell)}>Description</th>
                            </tr>
                          </thead>
                          <tbody>
                            {headers.map((header) => (
                              <tr key={header.name}>
                                <td {...stylex.props(styles.tableCell)}>
                                  <code>{header.name}</code>
                                </td>
                                <td {...stylex.props(styles.tableCell)}>
                                  {header.required ? 'Yes' : 'No'}
                                </td>
                                <td {...stylex.props(styles.tableCell)}>{header.description}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ) : null}

                  {hasPathParams || hasQueryParams ? (
                    <div
                      {...stylex.props(
                        styles.requestBlock,
                        hasScopes || hasHeaders ? styles.sectionGap : styles.afterDivider,
                      )}
                    >
                      <h3 {...stylex.props(styles.requestBlockTitle)}>Parameters</h3>

                      {queryParams !== null ? (
                        <div>
                          <h4 {...stylex.props(styles.requestBlockSubtitle)}>
                            Query parameters
                          </h4>
                          <div {...stylex.props(styles.tableScroll)}>
                            <table {...stylex.props(styles.paramTable)}>
                              <thead {...stylex.props(styles.paramTableHead)}>
                                <tr>
                                  <th {...stylex.props(styles.tableCell)}>Name</th>
                                  <th {...stylex.props(styles.tableCell)}>Type</th>
                                  <th {...stylex.props(styles.tableCell)}>Required</th>
                                  <th {...stylex.props(styles.tableCell)}>Description</th>
                                </tr>
                              </thead>
                              <tbody>
                                {queryParams.map((param) => (
                                  <tr key={param.name}>
                                    <td {...stylex.props(styles.tableCell)}>
                                      <code>{param.name}</code>
                                    </td>
                                    <td {...stylex.props(styles.tableCell)}>{param.type}</td>
                                    <td {...stylex.props(styles.tableCell)}>
                                      {param.required ? 'Yes' : 'No'}
                                    </td>
                                    <td {...stylex.props(styles.tableCell)}>
                                      {param.description}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      ) : null}

                      {pathParams !== null ? (
                        <div
                          {...stylex.props(hasQueryParams && styles.paramGroupSpacer)}
                        >
                          <h4 {...stylex.props(styles.requestBlockSubtitle)}>
                            Path parameters
                          </h4>
                          <div {...stylex.props(styles.tableScroll)}>
                            <table {...stylex.props(styles.paramTable)}>
                              <thead {...stylex.props(styles.paramTableHead)}>
                                <tr>
                                  <th {...stylex.props(styles.tableCell)}>Name</th>
                                  <th {...stylex.props(styles.tableCell)}>Type</th>
                                  <th {...stylex.props(styles.tableCell)}>Required</th>
                                  <th {...stylex.props(styles.tableCell)}>Description</th>
                                </tr>
                              </thead>
                              <tbody>
                                {pathParams.map((param) => (
                                  <tr key={param.name}>
                                    <td {...stylex.props(styles.tableCell)}>
                                      <code>{param.name}</code>
                                    </td>
                                    <td {...stylex.props(styles.tableCell)}>{param.type}</td>
                                    <td {...stylex.props(styles.tableCell)}>
                                      {param.required ? 'Yes' : 'No'}
                                    </td>
                                    <td {...stylex.props(styles.tableCell)}>
                                      {param.description}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}

                  {hasRequestBody ? (
                    <div
                      {...stylex.props(
                        styles.requestBlock,
                        hasScopes || hasHeaders || hasPathParams || hasQueryParams
                          ? styles.sectionGap
                          : styles.afterDivider,
                      )}
                    >
                      <h3 {...stylex.props(styles.requestBlockTitle)}>Request Body</h3>

                      {requestBody?.contentType ? (
                        <h4 {...stylex.props(styles.requestBlockSubtitle)}>
                          {requestBody.contentType}
                          {requestBody.required === false ? ' (optional)' : ' (required)'}
                        </h4>
                      ) : null}

                      {requestBodyFields !== null ? (
                        <div {...stylex.props(styles.tableScroll)}>
                          <table {...stylex.props(styles.paramTable)}>
                            <thead {...stylex.props(styles.paramTableHead)}>
                              <tr>
                                <th {...stylex.props(styles.tableCell)}>Name</th>
                                <th {...stylex.props(styles.tableCell)}>Type</th>
                                <th {...stylex.props(styles.tableCell)}>Required</th>
                                <th {...stylex.props(styles.tableCell)}>Description</th>
                              </tr>
                            </thead>
                            <tbody>
                              {requestBodyFields.map((field) => (
                                <tr key={field.name}>
                                  <td {...stylex.props(styles.tableCell)}>
                                    <code>{field.name}</code>
                                  </td>
                                  <td {...stylex.props(styles.tableCell)}>{field.type}</td>
                                  <td {...stylex.props(styles.tableCell)}>
                                    {field.required ? 'Yes' : 'No'}
                                  </td>
                                  <td {...stylex.props(styles.tableCell)}>
                                    {field.description}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : null}

                      {requestBodyExample !== null ? (
                        <div
                          {...stylex.props(
                            styles.codeExample,
                            requestBodyFields !== null && styles.blockGap,
                          )}
                        >
                          <pre {...stylex.props(styles.codePre)}>
                            <code {...stylex.props(styles.codeBlock)}>
                              {requestBodyExample}
                            </code>
                          </pre>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </section>
              ) : null}

              <section {...stylex.props(styles.endpointSection)}>
                <div {...stylex.props(styles.responseHeaderRow)}>
                  <h2 {...stylex.props(styles.sectionTitle)}>Responses</h2>
                  <div {...stylex.props(styles.responseStatusGroup)}>
                    {selectedRouteMeta.responses?.map((response) => {
                      const tone = getStatusTone(response.status)
                      const isActive = response.status === selectedResponse?.status
                      const toneStyle =
                        tone === 'server'
                          ? styles.statusServer
                          : tone === 'client'
                            ? styles.statusClient
                            : styles.statusSuccess
                      const activeToneStyle =
                        tone === 'server'
                          ? styles.statusServerActive
                          : tone === 'client'
                            ? styles.statusClientActive
                            : styles.statusSuccessActive

                      return (
                        <button
                          key={response.status}
                          type="button"
                          aria-pressed={isActive}
                          {...stylex.props(
                            styles.responseStatusButton,
                            !isActive && styles.responseStatusButtonHoverable,
                            toneStyle,
                            isActive && activeToneStyle,
                          )}
                          onClick={() => handleStatusSelect(response)}
                        >
                          {response.status}
                        </button>
                      )
                    })}
                  </div>
                </div>
                <div
                  {...stylex.props(styles.sectionDivider, styles.afterDivider)}
                  aria-hidden="true"
                />

                {selectedResponse ? (
                  <>
                    <p {...stylex.props(styles.responseSummary, styles.afterDivider)}>
                      <strong>
                        {selectedResponse.status} {selectedResponse.title}
                      </strong>
                      {' — '}
                      {selectedResponse.description}
                    </p>

                    {selectedResponseHeaders !== null ? (
                      <div {...stylex.props(styles.responseHeaders, styles.blockGap)}>
                        <h4 {...stylex.props(styles.responseHeadersTitle)}>Headers</h4>
                        <ul {...stylex.props(styles.responseHeadersList)}>
                          {selectedResponseHeaders.map((header) => (
                            <li key={header.name}>
                              <code>{header.name}</code> — {header.description}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}

                    {hasFields || hasExample ? (
                      <>
                        <div
                          {...stylex.props(
                            styles.responseBodyHeader,
                            selectedResponseHeaders !== null
                              ? styles.blockGap
                              : styles.sectionGap,
                          )}
                        >
                          {showResponseToggle ? (
                            <div {...stylex.props(styles.responseViewToggle)}>
                              <button
                                type="button"
                                aria-pressed={activeResponseView === 'table'}
                                {...stylex.props(
                                  styles.responseViewButton,
                                  activeResponseView !== 'table' &&
                                    styles.responseViewButtonHoverable,
                                  activeResponseView === 'table' &&
                                    styles.responseViewButtonActive,
                                )}
                                onClick={() => setResponseView('table')}
                              >
                                Fields
                              </button>
                              <button
                                type="button"
                                aria-pressed={activeResponseView === 'json'}
                                {...stylex.props(
                                  styles.responseViewButton,
                                  activeResponseView !== 'json' &&
                                    styles.responseViewButtonHoverable,
                                  activeResponseView === 'json' &&
                                    styles.responseViewButtonActive,
                                )}
                                onClick={() => setResponseView('json')}
                              >
                                JSON
                              </button>
                            </div>
                          ) : (
                            <span {...stylex.props(styles.responseBodyTitle)}>
                              Representation
                            </span>
                          )}

                          {activeResponseView === 'json' && selectedExample !== null ? (
                            <button
                              type="button"
                              {...stylex.props(
                                styles.iconButton,
                                styles.iconButtonHoverable,
                                styles.responseCopyButton,
                                responseJsonCopied && styles.iconButtonCopied,
                              )}
                              aria-label={
                                responseJsonCopied
                                  ? 'JSON response copied'
                                  : 'Copy JSON response'
                              }
                              title="Copy JSON response"
                              onClick={handleCopyResponseJson}
                            >
                              <Icon
                                name={responseJsonCopied ? 'check' : 'content_copy'}
                                style={styles.endpointCopyIcon}
                              />
                            </button>
                          ) : null}
                        </div>

                        {activeResponseView === 'table' && selectedFields !== null ? (
                          <div {...stylex.props(styles.responseFields)}>
                            <table {...stylex.props(styles.paramTable)}>
                              <thead {...stylex.props(styles.paramTableHead)}>
                                <tr>
                                  <th {...stylex.props(styles.tableCell)}>Field</th>
                                  <th {...stylex.props(styles.tableCell)}>Type</th>
                                  <th {...stylex.props(styles.tableCell)}>Description</th>
                                </tr>
                              </thead>
                              <tbody>
                                {selectedFields.map((field) => (
                                  <tr key={field.name}>
                                    <td {...stylex.props(styles.tableCell)}>
                                      <code>{field.name}</code>
                                    </td>
                                    <td {...stylex.props(styles.tableCell)}>{field.type}</td>
                                    <td {...stylex.props(styles.tableCell)}>
                                      {field.description}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : null}

                        {activeResponseView === 'json' && selectedExample !== null ? (
                          <div
                            {...stylex.props(styles.codeExample, styles.codeExampleInline)}
                          >
                            <pre {...stylex.props(styles.codePre, styles.codePreInline)}>
                              <code
                                {...stylex.props(styles.codeBlock, styles.codeBlockInline)}
                              >
                                {selectedExample}
                              </code>
                            </pre>
                          </div>
                        ) : null}
                      </>
                    ) : (
                      <p {...stylex.props(styles.responsePlaceholder)}>
                        No response body content.
                      </p>
                    )}
                  </>
                ) : (
                  <p {...stylex.props(styles.responsePlaceholder, styles.afterDivider)}>
                    No responses documented yet.
                  </p>
                )}
              </section>
            </article>
          ) : (
            <div {...stylex.props(styles.placeholder)}>
              Select an endpoint to view documentation.
            </div>
          )}
        </div>

        <div {...stylex.props(styles.rightSidebar)} ref={rightSidebarRef}>
          {isOverview ? (
            <aside {...stylex.props(styles.playground)} aria-label="Quick start example">
              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Quick start</h2>
                <div {...stylex.props(styles.codeExample)}>
                  <div {...stylex.props(styles.codeHeader)}>
                    <span {...stylex.props(styles.codeHeaderLabel)}>Fetch stop arrivals</span>
                    <button
                      type="button"
                      {...stylex.props(
                        styles.iconButton,
                        styles.iconButtonHoverable,
                        overviewCopied && styles.iconButtonCopied,
                      )}
                      aria-label={
                        overviewCopied ? 'Quick start copied' : 'Copy quick start example'
                      }
                      title="Copy quick start example"
                      onClick={handleCopyOverview}
                    >
                      <Icon
                        name={overviewCopied ? 'check' : 'content_copy'}
                        style={styles.copyIcon}
                      />
                    </button>
                  </div>
                  <pre {...stylex.props(styles.codePre)}>
                    <code {...stylex.props(styles.codeBlock)}>
                      <CodeLines code={SAMPLE_CURL} />
                    </code>
                  </pre>
                </div>
              </section>
              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Next steps</h2>
                <div {...stylex.props(styles.overviewNote)}>
                  <p {...stylex.props(styles.overviewNoteText)}>
                    Pick an endpoint from the reference navigation, copy a request in cURL, JSON,
                    Wget, or HTTPie, and inspect the response schema.
                  </p>
                </div>
              </section>
            </aside>
          ) : isAuthentication ? (
            <aside {...stylex.props(styles.playground)} aria-label="Authentication examples">
              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Authenticated request</h2>
                <div {...stylex.props(styles.codeExample)}>
                  <div {...stylex.props(styles.codeHeader)}>
                    <span {...stylex.props(styles.codeHeaderLabel)}>Bearer token</span>
                    <button
                      type="button"
                      {...stylex.props(
                        styles.iconButton,
                        styles.iconButtonHoverable,
                        authCopied && styles.iconButtonCopied,
                      )}
                      aria-label={
                        authCopied ? 'Authentication example copied' : 'Copy auth example'
                      }
                      title="Copy authentication example"
                      onClick={handleCopyAuthentication}
                    >
                      <Icon
                        name={authCopied ? 'check' : 'content_copy'}
                        style={styles.copyIcon}
                      />
                    </button>
                  </div>
                  <pre {...stylex.props(styles.codePre)}>
                    <code {...stylex.props(styles.codeBlock)}>
                      <CodeLines code={SAMPLE_CURL} />
                    </code>
                  </pre>
                </div>
              </section>
              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Create an API key</h2>
                <div {...stylex.props(styles.overviewNote)}>
                  <p {...stylex.props(styles.overviewNoteText)}>
                    Generate and manage credentials from your NYC Realtime Transit API account.
                  </p>
                  <Link to="/get-started" {...stylex.props(styles.overviewLink)}>
                    Get started →
                  </Link>
                </div>
              </section>
            </aside>
          ) : selectedRouteMeta ? (
            <aside {...stylex.props(styles.playground)}>
              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Request Examples</h2>

                <div {...stylex.props(styles.codeExample)}>
                  <div {...stylex.props(styles.codeHeader)}>
                    <div {...stylex.props(styles.formatGroup)}>
                      {REQUEST_FORMATS.map((format) => {
                        const isActive = requestFormat === format
                        return (
                          <button
                            key={format}
                            type="button"
                            aria-pressed={isActive}
                            {...stylex.props(
                              styles.formatButton,
                              !isActive && styles.formatButtonHoverable,
                              isActive && styles.formatButtonActive,
                            )}
                            onClick={() => setRequestFormat(format)}
                          >
                            {FORMAT_LABELS[format]}
                          </button>
                        )
                      })}
                    </div>

                    <button
                      type="button"
                      {...stylex.props(
                        styles.iconButton,
                        styles.iconButtonHoverable,
                        requestCopied && styles.iconButtonCopied,
                      )}
                      aria-label={requestCopied ? 'Request example copied' : 'Copy request sample'}
                      title="Copy request sample"
                      onClick={handleCopyRequestSample}
                    >
                      <Icon
                        name={requestCopied ? 'check' : 'content_copy'}
                        style={styles.copyIcon}
                      />
                    </button>
                  </div>

                  <pre {...stylex.props(styles.codePre)}>
                    <code {...stylex.props(styles.codeBlock)}>
                      <CodeLines code={requestFormatCode} />
                    </code>
                  </pre>
                </div>
              </section>

              <section>
                <h2 {...stylex.props(styles.playgroundTitle)}>Response Example</h2>

                <div {...stylex.props(styles.codeExample)}>
                  <div {...stylex.props(styles.codeHeader)}>
                    <div {...stylex.props(styles.formatGroup)}>
                      <span
                        {...stylex.props(
                          styles.formatButton,
                          styles.formatButtonActive,
                          styles.formatButtonStatic,
                        )}
                      >
                        {responseExampleLabel}
                      </span>
                    </div>
                    <button
                      type="button"
                      {...stylex.props(
                        styles.iconButton,
                        styles.iconButtonHoverable,
                        responseCopied && styles.iconButtonCopied,
                      )}
                      aria-label={
                        responseCopied ? 'Response example copied' : 'Copy response example'
                      }
                      title="Copy response example"
                      onClick={handleCopyResponseSample}
                    >
                      <Icon
                        name={responseCopied ? 'check' : 'content_copy'}
                        style={styles.copyIcon}
                      />
                    </button>
                  </div>

                  <pre {...stylex.props(styles.codePre)}>
                    <code {...stylex.props(styles.codeBlock)}>
                      <CodeLines code={responseExampleCode} />
                    </code>
                  </pre>
                </div>
              </section>
            </aside>
          ) : null}
        </div>
      </div>
    </div>
  )
}

export default Documentation
