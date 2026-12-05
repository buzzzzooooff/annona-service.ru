import { useOfficeScope } from '../officeScope';
import { getOffices } from '../api/adminApi';
import type { Office } from '../types/admin';
import { getApiErrorMessage } from '../api';

import { useEffect, useState, type FormEvent } from 'react';
import {
  createCategory,
  updateCategory,
  getCategories,
  getProducts,
  createProduct,
  updateProduct,
  updateProductStatus,
  getOfficePrices,
  createOfficePrice,
  updateOfficePrice,
} from '../api/catalogApi';
import type {
  ProductCategory,
  Product,
  OfficePrice,
} from '../types/catalog';
import './CatalogPage.css';
import { useAuth } from '../auth';

type Tab = 'products' | 'categories' | 'prices';

type ProductForm = {
  name: string;
  description: string;
  category: string;
  weight_grams: string;
  energy_kcal: string;
  is_halal: boolean;
  ingredients: string;
  allergens: string;
  is_active: boolean;
};

function asList<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];

  if (
    data &&
    typeof data === 'object' &&
    'results' in data &&
    Array.isArray((data as { results: unknown }).results)
  ) {
    return (data as { results: T[] }).results;
  }

  return [];
}

function errorMessage(error: unknown): string {
  return getApiErrorMessage(error, 'Не удалось выполнить операцию с каталогом.');
}

const emptyProductForm: ProductForm = {
  name: '',
  description: '',
  category: '',
  weight_grams: '',
  energy_kcal: '',
  is_halal: false,
  ingredients: '',
  allergens: '',
  is_active: true,
};

export default function CatalogPage() {
  const { user } = useAuth();
  const { officeId } = useOfficeScope();
  const isSuperadmin = user?.role === 'superadmin';

  const [tab, setTab] = useState<Tab>('products');

  const [categoryFilter, setCategoryFilter] = useState('');
  const [categories, setCategories] = useState<ProductCategory[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [offices, setOffices] = useState<Office[]>([]);
  const [officePrices, setOfficePrices] = useState<
    OfficePrice[]
  >([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const [categoryName, setCategoryName] = useState('');
  const [editingCategoryId, setEditingCategoryId] = useState<number | null>(
    null,
  );

  const [productForm, setProductForm] =
    useState<ProductForm>(emptyProductForm);
  const [editingProductId, setEditingProductId] = useState<number | null>(
    null,
  );
  const [productPhoto, setProductPhoto] = useState<File | null>(null);

  const [localOffice, setSelectedOffice] = useState('');
  const selectedOffice = officeId || localOffice;
  const [newPriceProduct, setNewPriceProduct] = useState('');
  const [newPrice, setNewPrice] = useState('');
  const [priceDrafts, setPriceDrafts] = useState<
    Record<number, { price: string; is_available: boolean }>
  >({});

  async function loadBaseData() {
    setLoading(true);
    setError('');

    try {
      const [categoryData, productData] = await Promise.all([
        getCategories(),
        getProducts(),
      ]);

      setCategories(asList<ProductCategory>(categoryData));
      setProducts(asList<Product>(productData));

      if (isSuperadmin) setOffices(asList<Office>(await getOffices()));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  async function loadOfficePrices(officeId: number) {
    try {
      const data = await getOfficePrices(officeId);
      const rows = asList<OfficePrice>(data);

      setOfficePrices(rows);

      const drafts: Record<
        number,
        { price: string; is_available: boolean }
      > = {};

      rows.forEach((item) => {
        drafts[item.id] = {
          price: item.price,
          is_available: item.is_available,
        };
      });

      setPriceDrafts(drafts);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  useEffect(() => {
    void loadBaseData();
  }, [isSuperadmin]);

  useEffect(() => {
    if (selectedOffice) {
      void loadOfficePrices(Number(selectedOffice));
    } else {
      setOfficePrices([]);
    }
  }, [selectedOffice]);

  async function handleCategorySubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError('');

    try {
      if (editingCategoryId) {
        await updateCategory(editingCategoryId, { name: categoryName });
      } else {
        await createCategory({ name: categoryName });
      }

      setCategoryName('');
      setEditingCategoryId(null);
      await loadBaseData();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  function editCategory(category: ProductCategory) {
    setCategoryName(category.name);
    setEditingCategoryId(category.id);
  }

  async function toggleCategory(category: ProductCategory) {
    setError('');

    try {
      await updateCategory(category.id, {
        is_active: !category.is_active,
      });
      await loadBaseData();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  function editProduct(product: Product) {
    setEditingProductId(product.id);
    setProductForm({
      name: product.name,
      description: product.description || '',
      category: String(product.category),
      weight_grams: String(product.weight_grams),
      energy_kcal: product.energy_kcal?.toString() ?? '',
      is_halal: product.is_halal,
      ingredients: product.ingredients || '',
      allergens: product.allergens || '',
      is_active: product.is_active,
    });
    setProductPhoto(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function resetProductForm() {
    setEditingProductId(null);
    setProductForm({
      ...emptyProductForm,
      category: categories[0] ? String(categories[0].id) : '',
    });
    setProductPhoto(null);
  }

  async function handleProductSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError('');

    try {
      const data = new FormData();

      data.append('name', productForm.name);
      data.append('description', productForm.description);
      data.append('category', productForm.category);
      data.append('weight_grams', productForm.weight_grams);
      data.append('energy_kcal', productForm.energy_kcal);
      data.append('is_halal', String(productForm.is_halal));
      data.append('ingredients', productForm.ingredients);
      data.append('allergens', productForm.allergens);
      data.append('is_active', String(productForm.is_active));

      if (productPhoto) {
        data.append('photo', productPhoto);
      }

      if (editingProductId) {
        await updateProduct(editingProductId, data);
      } else {
        await createProduct(data);
      }

      resetProductForm();
      await loadBaseData();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function toggleProduct(product: Product) {
    setError('');

    try {
      await updateProductStatus(product.id, !product.is_active);
      await loadBaseData();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function handleCreatePrice(event: FormEvent) {
    event.preventDefault();

    if (!selectedOffice || !newPriceProduct || !newPrice) {
      setError('Выберите офис, блюдо и укажите цену.');
      return;
    }

    setSaving(true);
    setError('');

    try {
      await createOfficePrice({
        office: Number(selectedOffice),
        product: Number(newPriceProduct),
        price: newPrice,
        is_available: true,
      });

      setNewPriceProduct('');
      setNewPrice('');
      await loadOfficePrices(Number(selectedOffice));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function savePrice(item: OfficePrice) {
    const draft = priceDrafts[item.id];
    if (!draft) return;

    setSaving(true);
    setError('');

    try {
      await updateOfficePrice(item.id, draft);
      await loadOfficePrices(Number(selectedOffice));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const availableProducts = products.filter(
    (product) => product.is_active,
  );

  const visibleOffices = isSuperadmin
    ? offices.filter((item) => item.is_active)
    : offices;

  return (
    <section className="catalog-page">
      <div className="catalog-heading">
        <div>
          <span className="eyebrow">АННОНА СЕРВИС</span>
          <h1>Каталог</h1>
          <p>Управление блюдами, категориями и ценами офисов.</p>
        </div>
      </div>

      <div className="catalog-tabs">
        <button
          className={tab === 'products' ? 'active' : ''}
          onClick={() => setTab('products')}
          type="button"
        >
          Блюда
        </button>
        {isSuperadmin && (
          <button
            className={tab === 'categories' ? 'active' : ''}
            onClick={() => setTab('categories')}
            type="button"
          >
            Категории
          </button>
        )}
        {isSuperadmin && (
          <button
            className={tab === 'prices' ? 'active' : ''}
            onClick={() => setTab('prices')}
            type="button"
          >
            Цены офисов
          </button>
        )}
      </div>

      {error && <div className="catalog-error">{error}</div>}

      {loading ? (
        <div className="catalog-empty">Загрузка каталога...</div>
      ) : (
        <>
          {isSuperadmin && tab === 'categories' && (
            <div className="catalog-panel">
              <h2>
                {editingCategoryId
                  ? 'Редактирование категории'
                  : 'Новая категория'}
              </h2>

              <form
                className="catalog-form catalog-inline-form"
                onSubmit={handleCategorySubmit}
              >
                <label>
                  Название категории
                  <input
                    value={categoryName}
                    onChange={(event) =>
                      setCategoryName(event.target.value)
                    }
                    placeholder="Например, Супы"
                    required
                  />
                </label>

                <div className="catalog-form-actions">
                  <button
                    className="catalog-button"
                    type="submit"
                    disabled={saving}
                  >
                    {saving ? 'Сохранение...' : 'Сохранить'}
                  </button>

                  {editingCategoryId && (
                    <button
                      className="catalog-button secondary"
                      type="button"
                      onClick={() => {
                        setEditingCategoryId(null);
                        setCategoryName('');
                      }}
                    >
                      Отмена
                    </button>
                  )}
                </div>
              </form>

              <div className="catalog-list">
                {categories.map((category) => (
                  <div className="catalog-list-row" key={category.id}>
                    <div>
                      <strong>{category.name}</strong>
                      <span
                        className={
                          category.is_active
                            ? 'catalog-status active'
                            : 'catalog-status inactive'
                        }
                      >
                        {category.is_active ? 'Активна' : 'Отключена'}
                      </span>
                    </div>

                    <div className="catalog-row-actions">
                      <button
                        className="catalog-button secondary"
                        onClick={() => editCategory(category)}
                        type="button"
                      >
                        Изменить
                      </button>
                      <button
                        className="catalog-button secondary"
                        onClick={() => void toggleCategory(category)}
                        type="button"
                      >
                        {category.is_active ? 'Отключить' : 'Включить'}
                      </button>
                    </div>
                  </div>
                ))}

                {categories.length === 0 && (
                  <div className="catalog-empty">
                    Категорий пока нет.
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === 'products' && (
            <>
              {isSuperadmin && (
                <div className="catalog-panel">
                  <h2>
                    {editingProductId ? 'Редактирование блюда' : 'Новое блюдо'}
                  </h2>

                <form className="catalog-form" onSubmit={handleProductSubmit}>
                  <div className="catalog-form-grid">
                    <label>
                      Название блюда
                      <input
                        value={productForm.name}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            name: event.target.value,
                          })
                        }
                        required
                      />
                    </label>

                    <label>
                      Категория
                      <select
                        value={productForm.category}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            category: event.target.value,
                          })
                        }
                        required
                      >
                        <option value="">Выберите категорию</option>
                        {categories
                          .filter((item) => item.is_active)
                          .map((category) => (
                            <option
                              value={category.id}
                              key={category.id}
                            >
                              {category.name}
                            </option>
                          ))}
                      </select>
                    </label>

                    <label>
                      Вес, граммы
                      <input
                        type="number"
                        min="1"
                        value={productForm.weight_grams}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            weight_grams: event.target.value,
                          })
                        }
                        required
                      />
                    </label>

                    <label>
                      Энергетическая ценность, Ккал
                      <input
                        type="number"
                        min="0"
                        value={productForm.energy_kcal}
                        onChange={(event) =>
                          setProductForm({ ...productForm, energy_kcal: event.target.value })
                        }
                      />
                    </label>

                    <label className="catalog-checkbox">
                      <input
                        type="checkbox"
                        checked={productForm.is_halal}
                        onChange={(event) =>
                          setProductForm({ ...productForm, is_halal: event.target.checked })
                        }
                      />
                      Халяль
                    </label>

                    <label>
                      Фотография
                      <input
                        type="file"
                        accept="image/*"
                        onChange={(event) =>
                          setProductPhoto(event.target.files?.[0] ?? null)
                        }
                      />
                    </label>

                    <label className="catalog-full-width">
                      Описание
                      <textarea
                        value={productForm.description}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            description: event.target.value,
                          })
                        }
                        rows={2}
                      />
                    </label>

                    <label>
                      Состав
                      <textarea
                        value={productForm.ingredients}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            ingredients: event.target.value,
                          })
                        }
                        rows={3}
                      />
                    </label>

                    <label>
                      Аллергены
                      <textarea
                        value={productForm.allergens}
                        onChange={(event) =>
                          setProductForm({
                            ...productForm,
                            allergens: event.target.value,
                          })
                        }
                        rows={3}
                        placeholder="Например, глютен, молоко"
                      />
                    </label>
                  </div>

                  <label className="catalog-checkbox">
                    <input
                      type="checkbox"
                      checked={productForm.is_active}
                      onChange={(event) =>
                        setProductForm({
                          ...productForm,
                          is_active: event.target.checked,
                        })
                      }
                    />
                    Блюдо активно
                  </label>

                  <div className="catalog-form-actions">
                    <button
                      className="catalog-button"
                      type="submit"
                      disabled={saving || categories.length === 0}
                    >
                      {saving ? 'Сохранение...' : 'Сохранить блюдо'}
                    </button>

                    {editingProductId && (
                      <button
                        className="catalog-button secondary"
                        type="button"
                        onClick={resetProductForm}
                      >
                        Отмена
                      </button>
                    )}
                  </div>

                  {categories.length === 0 && (
                    <p className="catalog-hint">
                      Сначала создайте хотя бы одну активную категорию.
                    </p>
                  )}
                  </form>
                </div>
              )}

              <div className="catalog-panel">
                <h2>Список блюд</h2>
                <label>Категория <select value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}><option value="">Все категории</option>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>

                <div className="catalog-product-list">
                  {products.filter((product) => !categoryFilter || String(product.category) === categoryFilter).map((product) => (
                    <article className="catalog-product" key={product.id}>
                      {product.photo ? (
                        <img
                          className="catalog-product-image"
                          src={product.photo}
                          alt={product.name}
                        />
                      ) : (
                        <div className="catalog-product-placeholder">
                          <span>Нет фото</span>
                        </div>
                      )}

                      <div className="catalog-product-info">
                        <div className="catalog-product-title">
                          <strong>{product.name}</strong>
                          <span
                            className={
                              product.is_active
                                ? 'catalog-status active'
                                : 'catalog-status inactive'
                            }
                          >
                            {product.is_active ? 'Активно' : 'Отключено'}
                          </span>
                        </div>
                        <span className="catalog-muted">
                          {product.category_name} · {product.weight_grams} г
                          {product.energy_kcal != null && ` · ${product.energy_kcal} Ккал`}
                          {product.is_halal && ' · Халяль'}
                        </span>
                        {product.description && (
                          <p>{product.description}</p>
                        )}
                        {product.ingredients && (
                          <span className="catalog-muted">
                            Состав: {product.ingredients}
                          </span>
                        )}
                        {product.allergens && (
                          <span className="catalog-muted">
                            Аллергены: {product.allergens}
                          </span>
                        )}
                      </div>

                      {isSuperadmin && (
                        <div className="catalog-row-actions">
                          <button
                            className="catalog-button secondary"
                            type="button"
                            onClick={() => editProduct(product)}
                          >
                            Изменить
                          </button>
                          <button
                            className="catalog-button secondary"
                            type="button"
                            onClick={() => void toggleProduct(product)}
                          >
                            {product.is_active ? 'Отключить' : 'Включить'}
                          </button>
                        </div>
                      )}
                    </article>
                  ))}

                  {products.length === 0 && (
                    <div className="catalog-empty">
                      Блюд пока нет. Добавьте первое блюдо выше.
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          {isSuperadmin && tab === 'prices' && (
            <div className="catalog-panel">
              <h2>Цены и доступность блюд</h2>

              <label className="catalog-select-organization">
                Офис
                <select
                  value={selectedOffice}
                  disabled={Boolean(officeId)}
                  onChange={(event) =>
                    setSelectedOffice(event.target.value)
                  }
                >
                  <option value="">Выберите офис</option>
                  {visibleOffices.map((office) => (
                      <option
                        value={office.id}
                        key={office.id}
                      >
                        {[office.organization_name, office.name].filter(Boolean).join(' — ')}
                      </option>
                    ))}
                </select>
              </label>

              {selectedOffice && (
                <>
                  <form
                    className="catalog-form catalog-price-create"
                    onSubmit={handleCreatePrice}
                  >
                    <h3>Назначить цену для офиса</h3>

                    <div className="catalog-form-grid">
                      <label>
                        Блюдо
                        <select
                          value={newPriceProduct}
                          onChange={(event) =>
                            setNewPriceProduct(event.target.value)
                          }
                          required
                        >
                          <option value="">Выберите блюдо</option>
                          {availableProducts.map((product) => (
                            <option
                              value={product.id}
                              key={product.id}
                            >
                              {product.name}
                            </option>
                          ))}
                        </select>
                      </label>

                      <label>
                        Цена, ₽
                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          value={newPrice}
                          onChange={(event) => setNewPrice(event.target.value)}
                          required
                        />
                      </label>
                    </div>

                    <button
                      className="catalog-button"
                      type="submit"
                      disabled={saving}
                    >
                      Добавить
                    </button>
                  </form>

                  <div className="catalog-list">
                    {officePrices.map((item) => {
                      const draft = priceDrafts[item.id] ?? {
                        price: item.price,
                        is_available: item.is_available,
                      };

                      return (
                        <div className="catalog-price-row" key={item.id}>
                          <strong>{item.product_name}</strong>

                          <label>
                            Цена, ₽
                            <input
                              type="number"
                              min="0"
                              step="0.01"
                              value={draft.price}
                              onChange={(event) =>
                                setPriceDrafts({
                                  ...priceDrafts,
                                  [item.id]: {
                                    ...draft,
                                    price: event.target.value,
                                  },
                                })
                              }
                            />
                          </label>

                          <label className="catalog-checkbox">
                            <input
                              type="checkbox"
                              checked={draft.is_available}
                              onChange={(event) =>
                                setPriceDrafts({
                                  ...priceDrafts,
                                  [item.id]: {
                                    ...draft,
                                    is_available: event.target.checked,
                                  },
                                })
                              }
                            />
                            Доступно
                          </label>

                          <button
                            className="catalog-button"
                            type="button"
                            disabled={saving}
                            onClick={() => void savePrice(item)}
                          >
                            Сохранить
                          </button>
                        </div>
                      );
                    })}

                    {officePrices.length === 0 && (
                      <div className="catalog-empty">
                        Для этого офиса пока не назначены цены.
                      </div>
                    )}
                  </div>
                </>
              )}

              {!selectedOffice && (
                <div className="catalog-empty">
                  Выберите офис, чтобы увидеть его цены.
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
