<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;

class Stock extends Model
{
    protected $fillable = ['ticker', 'name', 'sector', 'data_start_date', 'data_end_date', 'total_observations'];

    protected $casts = ['data_start_date' => 'date', 'data_end_date' => 'date'];

    public function models(): HasMany      { return $this->hasMany(PreTrainedModel::class); }
    public function predictions(): HasMany { return $this->hasMany(Prediction::class); }
    public function watchlists(): HasMany  { return $this->hasMany(Watchlist::class); }
    public function prices(): HasMany      { return $this->hasMany(StockPrice::class); }

    public function logoPath(): ?string
    {
        return match (strtoupper($this->ticker)) {
            'BBCA' => 'images/banks/bbca.png',
            'BBRI' => 'images/banks/bbri.png',
            'BMRI' => 'images/banks/bmri.png',
            'BBNI' => 'images/banks/bbni.png',
            default => null,
        };
    }
}
