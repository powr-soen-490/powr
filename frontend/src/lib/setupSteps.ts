// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The steps of setting up POWR, in one place: their ids, their order and every text that names
// them. The setup flow (pages/setup), its steps panel (SetupSteps) and Home's reminder
// (SetupChecklist, through useSetupStatus) all read them from here.

// Everything Home's reminder can list. Mapping the menu is done on its own page, and the first
// name is asked at sign-up (Settings changes it), so only the other steps are in the setup flow.
export type SetupStepId = 'name' | 'restaurant' | 'toast' | 'address' | 'vendors' | 'menu'
export type FlowStep = Exclude<SetupStepId, 'menu' | 'name'>

// A new account has no restaurant yet, so adding it comes first: every other step needs it.
export const FLOW_STEPS: FlowStep[] = ['restaurant', 'toast', 'address', 'vendors']

export function isFlowStep(id: SetupStepId): id is FlowStep {
  return id !== 'menu' && id !== 'name'
}

// Home's reminder for an account without a first name (one made before sign-up asked for it).
export const NAME_REMINDER = 'Add your first name'

type StepText = {
  panel: { title: string; detail: string } // the steps panel beside the flow
  question: { title: string; subtitle: string } // the flow's heading for the step
  summary: { done: string; later: string } // the flow's last screen
  reminder: string // Home's "Finish setting up POWR" card
}

export const STEP_TEXT: Record<FlowStep, StepText> = {
  restaurant: {
    panel: { title: 'Add your restaurant', detail: 'Its name, time zone and currency' },
    question: {
      title: 'What’s your restaurant called?',
      subtitle: 'POWR keeps your sales, forecast and orders under it.',
    },
    summary: { done: 'Your restaurant is added', later: 'Your restaurant' },
    reminder: 'Add your restaurant',
  },
  toast: {
    panel: { title: 'Connect Toast', detail: 'We import your past sales' },
    question: {
      title: 'Connect Toast',
      subtitle:
        'Paste your Toast API keys. POWR finds your restaurant and imports your sales, so the forecast uses your own numbers.',
    },
    summary: { done: 'Toast is connected', later: 'Connect Toast' },
    reminder: 'Connect Toast',
  },
  address: {
    panel: { title: 'Add your address', detail: 'Find vendors that deliver to you' },
    question: {
      title: 'Where do deliveries go?',
      subtitle:
        "Your restaurant's address. The vendor marketplace shows the vendors that deliver there.",
    },
    summary: { done: 'Your delivery address is saved', later: 'Your delivery address' },
    reminder: 'Add your delivery address',
  },
  vendors: {
    panel: { title: 'Add a vendor', detail: 'Who you buy from' },
    question: {
      title: 'Add a vendor',
      subtitle:
        'Someone you buy ingredients from. You can add their items and prices later on the Vendors page.',
    },
    summary: { done: 'Your first vendor is added', later: 'Your first vendor' },
    reminder: 'Add your vendors',
  },
}

// The steps panel starts with signing up, which is done before the flow opens.
export const ACCOUNT_STEP = { title: 'Create your account', detail: 'About 1 minute' }

// A step's number in the steps panel (1 is creating the account).
export function panelNumber(step: FlowStep): number {
  return FLOW_STEPS.indexOf(step) + 2
}
