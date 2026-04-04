export interface Product {
  id: number;
  name: string;
  description: string;
  price: number;
  image: string;
  category: string;
  thc?: string;
  cbd?: string;
  strain?: string;
}

export interface CartItem extends Product {
  quantity: number;
}
