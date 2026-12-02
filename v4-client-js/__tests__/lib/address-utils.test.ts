import { toBech32 } from '@cosmjs/encoding';

import { getInjectiveEvmAddress, validateInjectiveAddress } from '../../src/lib/address-utils';

// Derived from the 'test ... junk' mnemonic, which is also Hardhat account 0
const INJECTIVE_ADDRESS = 'inj17w0adeg64ky0daxwd2ugyuneellmjgnxf5vkec';
const EVM_ADDRESS = '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266';
const DYDX_ADDRESS = 'dydx14zzueazeh0hj67cghhf9jypslcf9sh2n5k6art';

describe('validateInjectiveAddress', () => {
  it.each([
    ['an Injective address', INJECTIVE_ADDRESS, true],
    ['a non-Injective bech32 address', DYDX_ADDRESS, false],
    ['a 32-byte Injective address', toBech32('inj', new Uint8Array(32)), false],
    ['an Injective address with a bad checksum', `${INJECTIVE_ADDRESS.slice(0, -1)}q`, false],
    ['an EVM address', EVM_ADDRESS, false],
    ['an empty string', '', false],
  ])('Validates %s as %s', (_, address, expected) => {
    expect(validateInjectiveAddress(address)).toEqual(expected);
  });
});

describe('getInjectiveEvmAddress', () => {
  it('Converts an Injective address to a checksummed EVM address', () => {
    expect(getInjectiveEvmAddress(INJECTIVE_ADDRESS)).toEqual(EVM_ADDRESS);
  });

  it('Throws on a non-Injective address', () => {
    expect(() => getInjectiveEvmAddress(DYDX_ADDRESS)).toThrow(
      `Invalid injective address: ${DYDX_ADDRESS}`,
    );
  });
});
