// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Usage events: what visitors and users do, counted by powr itself (no third-party trackers).
// The events table and endpoint come with the usage-events work in epic #30. Until then this
// records nothing; when it lands, only this function changes (to POST the event).
// access_request_submitted: someone sent the request-access form (#231), whatever the answer.
export type UsageEventName = 'landing_page_view' | 'access_request_submitted'

export function trackEvent(name: UsageEventName): void {
  void name
}
