import type { ReactNode } from "react";
import { formatPrice, type Card } from "../data";
import { t } from "../settings";
import CardTrend from "./CardTrend";
import Dialog from "./Dialog";
import { ManaText } from "./Mana";

interface Props {
  card: Card;
  onClose: () => void;
  children?: ReactNode; // what can be done with the card
  related?: ReactNode; // cards that go well with it
  trend?: ReactNode; // how it changes over time, by default the price and popularity of the card
}

export default function CardDialog({ card, onClose, children, related, trend }: Props) {
  let trendBox = trend;
  if (trend === undefined) {
    trendBox = <CardTrend card={card} />;
  }

  return (
    <Dialog label={card.name} onClose={onClose}>
      <div className="card-detail">
        <img className="card" src={card.image_normal} alt={card.name} />
        <div>
          <h2>{card.name}</h2>
          <p className="muted">
            <ManaText text={card.mana_cost} /> {card.type_line}
          </p>
          <p className="oracle">
            <ManaText text={card.oracle_text} />
          </p>
          <p>{t("cheapestPrint", { price: formatPrice(card) })}</p>
          <div className="actions">
            {children}
            <button type="button" className="quiet" onClick={onClose}>
              {t("close")}
            </button>
          </div>
        </div>
      </div>
      {trendBox}
      {related}
    </Dialog>
  );
}
