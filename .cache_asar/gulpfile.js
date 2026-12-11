const { series, src, dest } = require('gulp')
const inject = require('gulp-inject')
const babel = require('gulp-babel')
const uglify = require('gulp-uglify')
const browserify = require('browserify')
const source = require('vinyl-source-stream')
const del = require('del')

function convertJS(cb) {
  src('src/threePartyLogin/**/*.js')
    .pipe(babel({ presets: ['@babel/env'] }))
    .pipe(uglify())
    .pipe(dest('output'))
    .on('finish', function () {
      // 文件已经输出完毕，执行回调
      cb()
    })
}

function browserifyFn(cb) {
  const b = browserify({
    entries: 'output/index.js'
  })
  b.bundle()
    .pipe(source('bundle.js'))
    .pipe(dest('output/'))
    .on('finish', function () {
      // 文件已经输出完毕，执行回调
      cb()
    })
}

function createHtml(cb) {
  src('src/threePartyLogin/*.html')
    // 将指定的独立文件中的内容全部插入到HTML文件中指定的位置
    // 可以先利用相关插件将css、js文件处理（丑化压缩、自动前缀等）
    .pipe(
      inject(src(['output/bundle.js']).pipe(uglify()), {
        starttag: '<!-- inject:FileContent:{{ext}} -->', // '<!-- -->'这是关键，判断插入位置
        endtag: '<!-- endinject -->',
        relative: true,
        transform: function (filePath, file) {
          if (filePath.slice(-3) === '.js') {
            return '<script>' + file.contents.toString('utf8') + '</script>'
          }
          // 将文件内容作为字符串返回
          return file.contents.toString('utf8')
        }
      })
    )
    .pipe(dest('output/'))
    .on('finish', function () {
      // 文件已经输出完毕，执行回调
      cb()
    })
}

function copyIcon(cb) {
  src('src/threePartyLogin/*.ico')
    .pipe(dest('output/'))
    .on('finish', function () {
      // 文件已经输出完毕，执行回调
      cb()
    })
}

function clear(cb) {
  del(['output/**/*.js', 'output/hooks/'])
  cb()
}

exports.build = series(convertJS, browserifyFn, createHtml, copyIcon, clear)
