<?php

use Illuminate\Foundation\Application;
use Illuminate\Http\Request;

define('LARAVEL_START', microtime(true));

// Vercel serverless filesystem hanya writable di /tmp
$tmpStorage = '/tmp/storage';
foreach ([
    $tmpStorage,
    $tmpStorage.'/app',
    $tmpStorage.'/framework/cache/data',
    $tmpStorage.'/framework/cache/locks',
    $tmpStorage.'/framework/sessions',
    $tmpStorage.'/framework/views',
    $tmpStorage.'/logs',
] as $directory) {
    if (! is_dir($directory)) {
        mkdir($directory, 0777, true);
    }
}

require __DIR__.'/../vendor/autoload.php';

// Normalisasi SCRIPT_NAME & PHP_SELF agar routing Laravel/Livewire tidak terpotong prefix /api
$_SERVER['SCRIPT_NAME'] = '/index.php';
$_SERVER['PHP_SELF'] = '/index.php';

/** @var Application $app */
$app = require_once __DIR__.'/../bootstrap/app.php';
$app->useStoragePath($tmpStorage);

$app->handleRequest(Request::capture());
