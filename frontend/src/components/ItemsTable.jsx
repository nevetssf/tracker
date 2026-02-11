import React, { useMemo } from 'react'
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  flexRender,
} from '@tanstack/react-table'

function ItemsTable({ items }) {
  const columns = useMemo(
    () => [
      {
        accessorKey: 'title',
        header: 'Title',
        cell: ({ row, getValue }) => (
          <a href={row.original.url} target="_blank" rel="noopener noreferrer">
            {getValue()}
          </a>
        ),
      },
      {
        accessorKey: 'condition',
        header: 'Condition',
      },
      {
        accessorKey: 'price',
        header: 'Price',
        cell: ({ getValue }) => `$${getValue().toFixed(2)}`,
      },
      {
        accessorKey: 'shipping_cost',
        header: 'Shipping',
        cell: ({ getValue }) => {
          const cost = getValue()
          return cost === 0 ? 'Free' : `$${cost.toFixed(2)}`
        },
      },
      {
        accessorKey: 'total_cost',
        header: 'Total',
        cell: ({ getValue }) => `$${getValue().toFixed(2)}`,
      },
      {
        accessorKey: 'seller_name',
        header: 'Seller',
      },
      {
        accessorKey: 'seller_rating',
        header: 'Rating',
        cell: ({ getValue }) => {
          const rating = getValue()
          return rating ? `${rating.toFixed(1)}%` : 'N/A'
        },
      },
      {
        accessorKey: 'item_location',
        header: 'Location',
      },
      {
        accessorKey: 'first_seen',
        header: 'First Seen',
        cell: ({ getValue }) => new Date(getValue()).toLocaleDateString(),
      },
    ],
    []
  )

  const table = useReactTable({
    data: items,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  })

  if (items.length === 0) {
    return <div className="loading">No items found. Try running a scan.</div>
  }

  return (
    <table>
      <thead>
        {table.getHeaderGroups().map(headerGroup => (
          <tr key={headerGroup.id}>
            {headerGroup.headers.map(header => (
              <th
                key={header.id}
                onClick={header.column.getToggleSortingHandler()}
                style={{ cursor: 'pointer' }}
              >
                {flexRender(header.column.columnDef.header, header.getContext())}
                {{
                  asc: ' 🔼',
                  desc: ' 🔽',
                }[header.column.getIsSorted()] ?? null}
              </th>
            ))}
          </tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map(row => (
          <tr key={row.id}>
            {row.getVisibleCells().map(cell => (
              <td key={cell.id}>
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default ItemsTable
