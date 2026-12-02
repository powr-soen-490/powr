// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// This week's supplier orders, by delivery day. Same orders as the Recommended Orders mock.
const DELIVERIES = [
  { vendor: 'Costco', month: 'Oct', day: 14, items: 3, approved: false, total: 434 },
  { vendor: 'IGA', month: 'Oct', day: 15, items: 3, approved: false, total: 312 },
  { vendor: 'Maxi', month: 'Oct', day: 15, items: 2, approved: true, total: 93 },
]

export function UpcomingDeliveries({ onReview }: { onReview: () => void }) {
  return (
    <section className="card home-deliveries" aria-labelledby="home-deliveries">
      <div className="home-card-head">
        <div>
          <h2 id="home-deliveries" className="home-card-title">Upcoming deliveries</h2>
          <p className="label home-card-caption">This week's supplier orders</p>
        </div>
      </div>
      <ul className="home-list">
        {DELIVERIES.map((order) => (
          <li key={order.vendor} className="home-list-row home-delivery-row">
            <span className="home-date" aria-label={`Delivery ${order.month} ${order.day}`}>
              <span>{order.month}</span>
              <strong>{order.day}</strong>
            </span>
            <span className="home-list-main">
              <strong>{order.vendor}</strong>
              <span className="label">{order.items} items</span>
            </span>
            <span className={`home-status ${order.approved ? 'approved' : 'waiting'}`}>
              {order.approved ? 'Approved' : 'Needs approval'}
            </span>
            <strong className="home-delivery-total">${order.total}</strong>
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-primary home-deliveries-action" onClick={onReview}>
        Review orders
      </button>
    </section>
  )
}
