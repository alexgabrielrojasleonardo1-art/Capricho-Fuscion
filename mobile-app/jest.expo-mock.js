globalThis.expo = {
  EventEmitter: class {},
  SharedObject: class {},
  SharedRef: class {},
  NativeModule: class {},
  modules: {},
};
module.exports = {
  EventEmitter: globalThis.expo.EventEmitter,
  SharedObject: globalThis.expo.SharedObject,
  SharedRef: globalThis.expo.SharedRef,
  NativeModule: globalThis.expo.NativeModule,
  NativeModulesProxy: {},
  requireNativeModule: () => ({}),
  requireOptionalNativeModule: () => null,
  installExpoGlobalPolyfill: () => {},
};
