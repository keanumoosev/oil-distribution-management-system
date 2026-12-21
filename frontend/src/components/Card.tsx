interface CardProps extends React.HTMLAttributes<HTMLDivElement> { padded?: boolean; }

const Card = ({ padded = true, className = '', ...rest }: CardProps) => (
  <div className={`rounded-xl border border-gray-200 bg-white shadow-sm ${padded ? 'p-4 sm:p-5' : ''} ${className}`} {...rest} />
);

export default Card;
