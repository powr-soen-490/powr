// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// A request for access sent from the landing page (U-S #20, #231).
export interface AccessRequest {
  name: string
  email: string
  restaurant_name: string
  city: string
  pos: 'toast' | 'other'
  website: string | null
  note: string | null
  // The hidden honeypot field, sent as typed: people never see it, so only bots fill it in and
  // the server drops those requests.
  company_fax: string
}

// Sends the request. The endpoint, rate limit and "request received" email come with #234; until
// then nothing is sent or stored, and the form thanks the visitor all the same.
export async function submitAccessRequest(request: AccessRequest): Promise<void> {
  void request
}
