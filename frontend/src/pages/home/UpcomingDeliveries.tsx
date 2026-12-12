// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// This week's supplier orders, by delivery day. Same orders as the Recommended Orders mock.
const DELIVERIES = [
  { vendor: 'Costco', delivery: 'Wed, Oct 14', items: 3, approved: false, total: 434 },
  { vendor: 'IGA', delivery: 'Thu, Oct 15', items: 3, approved: false, total: 312 },
  { vendor: 'Maxi', delivery: 'Thu, Oct 15', items: 2, approved: true, total: 93 },
]

const money = (n: number) => `$${n.toLocaleString('en-US')}`

export function UpcomingDeliveries({ onReview }: { onReview: () => void }) {
  const approved = DELIVERIES.filter((order) => order.approved).length
  const total = DELIVERIES.reduce((sum, order) => sum + order.total, 0)
  return (
    <section className="card home-deliveries" aria-labelledby="home-deliveries">
      <div className="home-card-head">
        <div>
          <h2 id="home-deliveries" className="home-card-title">
            This week's orders
          </h2>
          <p className="label home-card-caption">
            {DELIVERIES.length} suppliers · {approved} approved, {DELIVERIES.length - approved}{' '}
            waiting
          </p>
        </div>
      </div>
      <ul className="home-list">
        {DELIVERIES.map((order) => (
          <li key={order.vendor} className="home-list-row home-delivery-row">
            <span className="home-list-main">
              <strong>{order.vendor}</strong>
              <span className="label">
                Delivery {order.delivery} · {order.items} items
              </span>
            </span>
            <strong className="home-delivery-total">{money(order.total)}</strong>
            <span className={`home-status ${order.approved ? 'approved' : 'waiting'}`}>
              {order.approved ? 'Approved' : 'Waiting'}
            </span>
          </li>
        ))}
      </ul>
      <div className="home-deliveries-foot">
        <span className="label">Total this week</span>
        <strong className="home-deliveries-sum">{money(total)}</strong>
      </div>
      <button type="button" className="btn btn-primary home-deliveries-action" onClick={onReview}>
        Review orders
      </button>
    </section>
  )
}
