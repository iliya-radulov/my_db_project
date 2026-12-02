# Phase 2 inventory (step C6): read-only

Date: 2026-12-02

Read-only inventory. It computes no CALPHAD equilibrium, no SISSO prediction, no ensemble and no verdict, and it chooses no candidate. Eligibility is four mechanical rules; the table does not rank. No key is printed or stored.

TDB folder: `data/tdb/sgte_binary`. Pool: Fe-La-Si, B-Fe-Nd, Mn-Ni-Sn, Cr-Fe-Ni, Al-Fe-Mn, Mn-Ni-Si, Co-Ge-Mn, Ga-Mn-Ni, In-Mn-Ni, Fe-P-Si, Gd-Ge-Si, Co-Mn-Si, Fe-Mn-P, Al-Fe-Si.

## 1. TDB coverage

Lineages are **available lineages after audit, upper bound for G2** (G2 needs at least 2 lineages SURVIVING the evaluation on every edge). Files are those that pass the engine's audit (`audit_binary_candidates`).

| system | pair: lineages after audit (names) | min over edges | pairs with no assessment | audit exclusions |
|---|---|---|---|---|
| Fe-La-Si | FE-LA 2 (Pov09, Su23), FE-SI 5 (Cui17, Lac91, Ohn12, Wit23, Yua14), LA-SI 2 (Xu20, Zho10) | 2 | none |  |
| B-Fe-Nd | B-FE 7 (Hal94, Pal01, Pan91, Rom02, Tak20, Wit19, Yos08), B-ND 4 (Che19, Che98, Hal95, Zho16), FE-ND 3 (Che16, Hal95, Wan16) | 3 | none |  |
| Mn-Ni-Sn | MN-NI 4 (Fra07, Liu08, Mie01, Wal19), MN-SN 2 (Liu04, Mie01), NI-SN 10 (Ber16, Don13, Gho99, Lia22, Liu04, Liu05, Liu13, Mie03, Zem12, Zha21) | 2 | none |  |
| Cr-Fe-Ni | CR-FE 6 (And87, Her82, Jac18, Laf21, Ost20, Zha23), CR-NI 6 (Din86, Hal06, Lee92, Per24, Tan16, Zha20), FE-NI 10 (Ans00, Ans95, Cac10, Dup03, Jac23, Ohn19, Wit23, Xin85, Xio11, Zha23) | 6 | none | CR-FE: 1 excluded; CR-NI: 1 excluded |
| Al-Fe-Mn | AL-FE 10 (Ila23, Jac09, Mie15, Mur21, Ran19, Sei93, Sun09, Zha07, Zhe17, Zie18), AL-MN 8 (Cui17, Dju12, Du07, Jan92, Jan98, Liu99, Mie19, Zhe18), FE-MN 5 (Hua87, Hua89, Jac23, Lee89, Wit04) | 5 | none | FE-MN: 2 excluded |
| Mn-Ni-Si | MN-NI 4 (Fra07, Liu08, Mie01, Wal19), MN-SI 5 (Ber14, Che95, Lon18, Tib91, Zhe15), NI-SI 9 (Du99, Lin96, Mie05, Tan19, Tok01, Tok03, Tok04, Wit23, Yua12) | 4 | none |  |
| Co-Ge-Mn | CO-GE 3 (Don13, Kor04, Zen19), CO-MN 1 (Hua89), GE-MN 2 (Ber14, Ber15) | 1 | none |  |
| Ga-Mn-Ni |  |  | Ga-Mn | ERROR: RuntimeError: Need 3 binary pairs for ['GA', 'MN', 'NI'], found 2 |
| In-Mn-Ni | IN-MN 1 (Wan15), IN-NI 2 (Cao13, Dor18), MN-NI 4 (Fra07, Liu08, Mie01, Wal19) | 1 | none |  |
| Fe-P-Si | FE-P 4 (Gus90, Mie14, Oht06, Shi96), FE-SI 5 (Cui17, Lac91, Ohn12, Wit23, Yua14), P-SI 4 (Din04, Don21, Fav24, Lia14) | 4 | none |  |
| Gd-Ge-Si | GD-GE 1 (Che08), GD-SI 1 (Hua07), GE-SI 2 (Ber92, Ole84) | 1 | none |  |
| Co-Mn-Si | CO-MN 1 (Hua89), CO-SI 2 (Cho92, Zha06), MN-SI 5 (Ber14, Che95, Lon18, Tib91, Zhe15) | 1 | none |  |
| Fe-Mn-P | FE-MN 5 (Hua87, Hua89, Jac23, Lee89, Wit04), FE-P 4 (Gus90, Mie14, Oht06, Shi96), MN-P 3 (Mie01, Mie14, Tok07) | 3 | none | FE-MN: 2 excluded |
| Al-Fe-Si | AL-FE 10 (Ila23, Jac09, Mie15, Mur21, Ran19, Sei93, Sun09, Zha07, Zhe17, Zie18), AL-SI 5 (Feu97, Jac96, Lia14, Mey86, Tan12), FE-SI 5 (Cui17, Lac91, Ohn12, Wit23, Yua14) | 5 | none | AL-SI: 1 excluded |

### Accepted binary files, per-file sha256, NOT the engine's collection hash

**Fe-La-Si**

- FE-LA: `FeLa-23Su.tdb` 825f2df5101d7cd0ffc67189cdf39deafb558ee98683104161a1685df56125e3; `FeLa-09Pov.tdb` 93c713b8df680ffc2a6e483c568e88db56d841f5c4839e0b7f81a83cd305339f
- FE-SI: `FeSi-23Wit.tdb` 186057838279687890388d53d0898afaadcb01a9b56baec2b846f197b4ac37b6; `FeSi-17Cui.tdb` 93d3ce80d5ece2c2aaba3e0410cf53d17fb26458c97d884abc9a681326a5eb78; `FeSi-14Yua.tdb` b45ac7c1e94df43853b00f85aca124c47a7473ee1e3cfae89ca2cf76d1094d3b; `FeSi-12Ohn.tdb` e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3; `FeSi-91Lac-LB.tdb` b0825ae47e3165133b7f6c7d1bf5c189071c91729f4b9dc42e76ad9d081d4561
- LA-SI: `LaSi-20Xu.tdb` 63d465a532cafc3bb12c3c7b57b492f98cfc27ea98d6ddae283550418d1f7898; `LaSi-10Zho.tdb` 40aef7ee33d576b98abd9f21db5f7c63c3b992b1f0e9048e96fab072d8c769df

**B-Fe-Nd**

- B-FE: `FeB-20Tak.tdb` 17fba6129d08f63e0d3725813578443a16b5ed00be2a1edca5cad04e5fe9315c; `FeB-19Wit.tdb` a20e39e4c8231b9ef69fed71aa7c23195d88d62d6db3aacc248fcd404445df70; `FeB-08Yos.tdb` bca7bc67b25d3e8bfbee09d03e47ecdb901b39084cb66856cc2a725a070ee6f1; `FeB-02Rom.tdb` 76003da4f9d7a948978d07416cd8c6fc6849efd95bd33ef34a5216ede742c992; `FeB-01Pal.tdb` d868b8575842d60b902a516560a74f20e76d051efc995445aa9be40f1d01aabf; `FeB-94Hal-LB.tdb` 724a628400ef810cb479abfadf4cb9931f7b146840942f0561e61a99cf63763b; `FeB-91Pan.tdb` 9f52784aa22c8ff3f0897df2ad6878b58c903241f0983e5430d5ca3db77f2e44
- B-ND: `NdB-19Che.tdb` dff8ac7c4ad64e6cd77451678648ddc632f81955b472bdbe3a41284d537c98af; `NdB-16Zho-corrected.tdb` cae81a496f38b11baf672c692c03e03d65f243a869a4f0715776789e813528e3; `NdB-98Che.tdb` 502e0edcb7d117b4a2497ba7d44c99b5143944f45175f4c54963b4d25486498a; `NdB-95Hal-LB.tdb` a14f51e14303dba1076678e971c46f3a5a25cd24659c1aaedf8f6e472e183a1b
- FE-ND: `FeNd-16Che.tdb` e50d3fee1b48c398f2a24f8c5a181a40b45eb4a8acc42b184e1824fdda0fe6ff; `FeNd-16Wan.tdb` fa02ac1db21fdc42395a2ebd7918221fea9bf7fd924ce6942972e977681649e4; `FeNd-95Hal-LB.tdb` ab4a9e90b16a414a4eb6d9d39cae634150efd7762fdd236541a9e2b623a8f870

**Mn-Ni-Sn**

- MN-NI: `MnNi-19Wal-4sl.tdb` 6d03ce76bc9ea5d67068655020ae6781bb4f8710bdc3e3f926b191f5c2c949cb; `MnNi-19Wal.tdb` a1c3320a40c90e99efdae9106728605993609231d7fc238e09cd8529db4f7638; `MnNi-08Liu.tdb` 7bcf108656ae69db1b08b82fe6b168a952674dfa0161c8efc123554cbb8b5214; `MnNi-07Fra-2SL.tdb` 0484cb934a365f175b5b6890216670d3f56a9992d327952d4e55353bb610a19f; `MnNi-07Fra-no-wildcards.tdb` d0981ad5d93e98725144bc0de1431add4fd0845cb738ca378b07f311aebc0eca; `MnNi-07Fra.tdb` 558d698d326d88c8a3b2be23be487c96b069602a7dd75dad5b7855017e150642; `MnNi-01Mie.tdb` e2b0b529a311eb052d2b0f0161166ae04c703319f45e59f28713a6e857bc37be
- MN-SN: `MnSn-04Liu.tdb` 6e280c7deef7994250989ec67fca0711dda5c061ef2b1fad2c95adff1fe35b21; `MnSn-01Mie.tdb` d25c910b69f2cf886904751ce699861c902ba4c4be6f6b571f213aa352f40d2d
- NI-SN: `NiSn-22Lia.tdb` 71bc441b3e8ce8cf804f762c1f845579b54e1b27222e00cbeb584eb6bb3e730b; `NiSn-21Zha.tdb` 6200df0f25695f406304ab867660d8db704c43f5b775c0106b4d0af5004b07ca; `NiSn-16Ber.tdb` 60b3cb64e41801701509dd3c9970b62c9b4aa4d36aedb251a3fa2bd1a29170f1; `NiSn-13Don.tdb` 1ec92032331a26efcb6f105ebbd84567ec0ff3ddcf552ef573039cc5f42c2cd7; `NiSn-13Liu-fractional.tdb` 9456f6462e88edd86056fd480bdabf6ca1fed85b2a2207de33d920b2f4ebcada; `NiSn-13Liu.tdb` e4e7faf54d0e9f3580a0ebd78fb38138d1943ded6c8b241e8bd5379190ad1ce9; `NiSn-12Zem.tdb` e035e90c6e12d1ba7660af704042db15cfae0169c87dddf144bc4f016371767a; `NiSn-05Liu.tdb` 98f3d4a745f05d8d423af00cd9f6880a5443ab97eb7166791edd1d3ebb5f661c; `NiSn-04Liu.tdb` 061359e985b11ca5a7efb8a174aba2bbd91da01eb7998e717e8d3e5dd85e6823; `NiSn-03Mie.tdb` bf702f4f673747c5534ef9e8733edeea11fa6a8391cdcdf0f4605b7d9737da6f; `NiSn-99Gho.tdb` 1a39810f3db73ba04d884e159234ba41900bfeaee955a82121df27a6a70d5eb7

**Cr-Fe-Ni**

- CR-FE: `CrFe-23Zha.tdb` 093591c8faaf3d7d245f74994a48296529fb11f8e3413b4e43127195da675cd6; `CrFe-21Laf.tdb` a466cbb58ce8fff8fdf17e733aca444159849b99ad58a98cf499bdf444bf95ac; `CrFe-20Ost.tdb` c009125a792bbcf5101b4ed48c62f95d5c72499ab184c3a5bbe8e400bc45f9b0; `CrFe-18Jac.tdb` 97353b426c2d299a2d1b73107eb46563ba26c48fde727232f57b1930b5d512b8; `CrFe-87And-LB.tdb` aee44c07511fe31fafc1820fb834ac00d83c33694bee14d12683186b365a4128; `CrFe-82Her.tdb` a426ac8fa1a94471f75c7e0d4516289611e7f9daa425b1e4f3994192ab647c6f
- CR-NI: `CrNi-24Per.tdb` 100f33b41b3fe0b5b2f029d22feb3a4db1c238b0e864dffb97ff8ba1a1cb0adf; `CrNi-20Zha.tdb` 9d385c721c9df9cd4949cee2e22da801227fbbb920aea77f82546e638f4dbc72; `CrNi-16Tan.tdb` d6a051a1fa81b2256ddc76ac32d7b614036cbad64dd32aad3738caebac4a662f; `CrNi-06Hal.tdb` c4cfbab32c583ed34c0ef4efb4c756ded81da7d0daa10ba8b214f9af05bb65ca; `CrNi-92Lee-LB.tdb` 5efa2cd29b52a1041c18ba4d324ffd2bc113b086a5a67d9a4528241300b73cb2; `CrNi-86Din.tdb` 83ef9abf459d8a802f801dea51574fc32f1979d74d7c8cc734b412de5dff3c09
- FE-NI: `FeNi-23Jac.tdb` 1c6890e44cf1a0f48f1c1424b66cc59e4f8b5921863458aeca158f2b1a7c5b9b; `FeNi-23Wit.tdb` 65e467a6d693b565c8f73beb62efa4b5420704ab8533fae1b30e01308b261a76; `FeNi-23Zha.tdb` c205b78c12aa1e7362c21bf3dde8a1dacf4a48c08a2e1a61d69d695dac2a3017; `FeNi-19Ohn.tdb` ce2ce2a7c3f6c47575f5dda0c2f63c73d4ab0d99638f75adb953226a13537fc8; `FeNi-11Xio.tdb` 220b0102be8248795839cf026450b3247ae7d2979def2424c876572211d16966; `FeNi-10Cac.tdb` 37c0af627bda598904d46d4e9102e40d34491d6e26624eec256b91987628b4b3; `FeNi-03Dup-LB.tdb` f10470dbf794292e45191eb5a757e818280cd6eb3961a182ab4876c087168b74; `FeNi-03Dup-mod.tdb` 7ec5d4a5548add6917ce41483775e43d672505f225e83cb4628d3719723cbba5; `FeNi-00Ans-2SL.tdb` 79b9e2435a00dd13114a6ab484f46b25cd1262873c905b8a75b9ef484682ea7f; `FeNi-00Ans-4SL.tdb` a4d9738122fd5737ada943edafad1a4fd4b80104d6e84e0d482af41ef0d9459f; `FeNi-95Ans.tdb` e629405a3fc1ba63c082eb583e87a290b6f68c780f5b3ece09f766636fb51022; `FeNi-85Xin.tdb` 89060926e9804263dac9b21393a3ed417ec0f6455d0327448a94f47d41844770

**Al-Fe-Mn**

- AL-FE: `AlFe-23Ila.tdb` 2210cc1e5240d7500fc61c5b76b62824d379c3651579f2e15d78d23ab5774f10; `AlFe-21Mur.tdb` 01ab7de1d7d061d43ce85c7eec2b69ddb2da2697be786914c2781796d42be107; `AlFe-19Ran.tdb` 7b14112fd3ae4d9c28eeaf82bd014bac2dc7d01240864e033355e170ba74fb9e; `AlFe-18Zie.tdb` 7be8d8a9158e1e624f9de2185cbfb13684569190b4c9b32b63b4fbd17a8f519a; `AlFe-17Zhe.tdb` ebe1dc119ebdbd61f4816770bd724ebb0f3589c9426dcf664ac2ae9791a38cfe; `AlFe-15Mie.tdb` b767413d93e5b7101bfdc52a40b8576a86911ec804d4556ec5d8320521396148; `AlFe-09Jac.tdb` 3a7e20dfdebcf7111cd54058c274a0f8eef5922bc23e245d7216daa4545b7f73; `AlFe-09Sun-no-option-F.tdb` 884d6fe9e57d8ed3070359cca0e94a13def64865778691cae1700b6b3e5ee075; `AlFe-09Sun.tdb` 5d81bdcb3a4d8f17612980486163cba99fe8f8b195d242369eaaab87c8f008dd; `AlFe-07Zha.tdb` 64a98b3da69234a790b1faf937696b4ffd70dbf885a4c9dda2af0fd121d35938; `AlFe-93Sei-LB.tdb` 565fb0ca7ceedee4e0be6840cbe46ab4aa3171ca5952293bbc3d8b7e69b2027f
- AL-MN: `AlMn-19Mie.tdb` a02590e2b9ef31d51065ddc9fec359d21934a44bb6cca8a39fbe68a4448005c8; `AlMn-18Zhe-mod.tdb` 383980a3e00505bb1bea7325a5b78cf50664df19adce679e7fa7139775d78dbf; `AlMn-18Zhe.tdb` 466b13922fa4597eea042a33263acb3d0f2deced3abbae5759225035a4d60023; `AlMn-17Cui.tdb` 9e3ba0c71ba4440c9a4fd79b4bb6c590ca993e2a141a81daf9d1e533dacc42c2; `AlMn-12Dju.tdb` 2ec7184c9b84351908598a880e4d0176e30f74e4a256b777356e1701f23ce40a; `AlMn-07Du.tdb` 4ae5aff6bfd8f63ddb0b703c1bc5230eb0854be1683821fcd68702ebf86cc1a1; `AlMn-99Liu-LB.tdb` 0984f6432fe9feec050bbf07d239613b47ecc06d9c3f6c184f7f7b2dde34c077; `AlMn-98Jan.tdb` aefb06e2e257b9aa3d6a6a4cf8a114d1e030339a073775baec0a1e4142fe3234; `AlMn-92Jan.tdb` 2ba454e592e714093688a2689bbaf18a3fd93e81742cf1616194509f6fec95b0
- FE-MN: `FeMn-23Jac.tdb` b1d4b760eabbecaed228481258d9ed0e492ec87a500710a4da07f623450ad371; `FeMn-04Wit.tdb` df83d83606098227a3c4ec8e0ae81239ccda189f63af5f7ee1886a8a2b90d8c7; `FeMn-89Hua-LB.tdb` e2d34b9be367a6592d55ec938ccbdd03ee8ff5fe60c738aef370802237c719fb; `FeMn-89Hua-modified.tdb` 8767948ee291af1ef9b059b2c7afcc03d248c90512e1b6d2fb52f40903dd06e4; `FeMn-89Lee.tdb` 8d5883ffc9634f3577d0b3ded68da5f3f96c501faa7893d2fbba9bbe29c1d1bd; `FeMn-87Hua.tdb` 3c63e147d2ae5b365173e4eccd8453ec996a1703a13442fe2ac6eb4b563f7d23

**Mn-Ni-Si**

- MN-NI: `MnNi-19Wal-4sl.tdb` 6d03ce76bc9ea5d67068655020ae6781bb4f8710bdc3e3f926b191f5c2c949cb; `MnNi-19Wal.tdb` a1c3320a40c90e99efdae9106728605993609231d7fc238e09cd8529db4f7638; `MnNi-08Liu.tdb` 7bcf108656ae69db1b08b82fe6b168a952674dfa0161c8efc123554cbb8b5214; `MnNi-07Fra-2SL.tdb` 0484cb934a365f175b5b6890216670d3f56a9992d327952d4e55353bb610a19f; `MnNi-07Fra-no-wildcards.tdb` d0981ad5d93e98725144bc0de1431add4fd0845cb738ca378b07f311aebc0eca; `MnNi-07Fra.tdb` 558d698d326d88c8a3b2be23be487c96b069602a7dd75dad5b7855017e150642; `MnNi-01Mie.tdb` e2b0b529a311eb052d2b0f0161166ae04c703319f45e59f28713a6e857bc37be
- MN-SI: `MnSi-18Lon.tdb` af43e353fc789e4831cbc517ee6f688b97e33928b3ec61f94f8b4aac391e0fae; `MnSi-15Zhe.tdb` 8a1bc52c308087599e4a2c22797c763b4f0192a92557c44494cfba4eb6655476; `MnSi-14Ber.tdb` 818a38de8ed219018c50f899f5593adf9c86c24e69492b05eeaf41981b8688a4; `MnSi-95Che.tdb` 77fa334a7463bc20e5f29e88f1f277e52fee48ee2af9b7ae1e1ebe4c439e43a6; `MnSi-91Tib-LB.tdb` 96ffc32b1928cce34f0e6217a4effa9c70cb4e3bae3b28eba4df73fb657a0d9b
- NI-SI: `NiSi-23Wit.tdb` 1e259769eaadd7a64184c2b263061a6553bcd90500019636848428280043a33c; `NiSi-19Tan.tdb` 475fc5ee08a75ffd033537e4d748816b8a4e06bf5b9340f90c895732ee17246e; `NiSi-12Yua-condensed.tdb` e633542474820818833e1ad78ce65a59febe182fee88059fcc3ead56ab121166; `NiSi-12Yua.tdb` 8ae79a3ebc52338b4e53f1c3eb67e682d1d3004354d9e112de2c87ec59152b48; `NiSi-05Mie.tdb` 9648c90351118a833dbb4bb01eb6734f0447bec80300fc4130b1a3e732ca6d24; `NiSi-04Tok.tdb` fddb61bcca4568f77034e11255567e0cd5f1733aaa59c25c4f122800fec82bc3; `NiSi-03Tok.tdb` ee5e3bdd5a592a96a3bea647db8007d37877bc343d1cba350167281726a1d333; `NiSi-01Tok.tdb` 9ab1c4ee638279e6f5bb7849086025714b58118c973067abf979207e70939150; `NiSi-99Du.tdb` d88fb63b655b962304227c0137681432fa1c06fa022cc1ede410bb51b47c1d07; `NiSi-96Lin-LB.tdb` 5c51324a82a8ab237df0ef84f0fdbd20c9228aac598822c250e3e5d259e84d02

**Co-Ge-Mn**

- CO-GE: `CoGe-19Zen-ass.tdb` de75e3c47d8e84dbf939a028f92101d404527917ff7a8a705aabf8a3efe320ec; `CoGe-19Zen-sub.tdb` 2837674f94c2f6612fe467d09fc153191e6036214b485c689de723f3b09c8135; `CoGe-13Don.tdb` 160f80fc562e4adc1997702994ff940a74f7bce2be10fe08eb3b1a08ca3333b1; `CoGe-04Kor-LB.tdb` 526f50de552aafad130e5f8e677d5d594e977c91b7f8fb6928e640177ad3577d
- CO-MN: `CoMn-89Hua-LB.tdb` a3d3f4e459bb121288c6cfc08653ea4de88244f933ffa8753e147de299943718
- GE-MN: `GeMn-15Ber.tdb` da527b95e844a2c05cdbe3cf0e1fed0110d98f739ebe393bb8621c81686c9817; `GeMn-14Ber.tdb` 4243bd74c559c91eeb7c71acf2cbf638400c8237a00c1f75d3c66f8b80d563b3

**In-Mn-Ni**

- IN-MN: `InMn-15Wan.tdb` 213bd22e68c918e1d82b67797f37b7f51e43957bb8eeb8ab117064c191d6fdcf
- IN-NI: `InNi-18Dor.tdb` 36968af0e9cc88ce80e3a5152deecfee885c9c8d16f4b20314736f0048135f98; `InNi-13Cao.tdb` 34c0438a40de80b3abb6e1468b276a996d24db9d293b89f983d5e2301d3c1d8c
- MN-NI: `MnNi-19Wal-4sl.tdb` 6d03ce76bc9ea5d67068655020ae6781bb4f8710bdc3e3f926b191f5c2c949cb; `MnNi-19Wal.tdb` a1c3320a40c90e99efdae9106728605993609231d7fc238e09cd8529db4f7638; `MnNi-08Liu.tdb` 7bcf108656ae69db1b08b82fe6b168a952674dfa0161c8efc123554cbb8b5214; `MnNi-07Fra-2SL.tdb` 0484cb934a365f175b5b6890216670d3f56a9992d327952d4e55353bb610a19f; `MnNi-07Fra-no-wildcards.tdb` d0981ad5d93e98725144bc0de1431add4fd0845cb738ca378b07f311aebc0eca; `MnNi-07Fra.tdb` 558d698d326d88c8a3b2be23be487c96b069602a7dd75dad5b7855017e150642; `MnNi-01Mie.tdb` e2b0b529a311eb052d2b0f0161166ae04c703319f45e59f28713a6e857bc37be

**Fe-P-Si**

- FE-P: `FeP-14Mie.tdb` dd88469e10d0e1594a2a01bea3edb5acebd0adbbed7b6d2462d015788d5ed152; `FeP-06Oht.tdb` eb48bb3f75bf74af270e5f4b038cec7813c1ca7bc05b524e9a6987be436ff3f8; `FeP-96Shi.tdb` 24a34412d29b7eb07f910edcca192f9f124a0136ef5003003e639be449b7ac2d; `FeP-90Gus-LB.tdb` fc41a6717da7517e23ad2b3550a4c5ad70745d1ac2862ef1d8bd26f98f5646ba
- FE-SI: `FeSi-23Wit.tdb` 186057838279687890388d53d0898afaadcb01a9b56baec2b846f197b4ac37b6; `FeSi-17Cui.tdb` 93d3ce80d5ece2c2aaba3e0410cf53d17fb26458c97d884abc9a681326a5eb78; `FeSi-14Yua.tdb` b45ac7c1e94df43853b00f85aca124c47a7473ee1e3cfae89ca2cf76d1094d3b; `FeSi-12Ohn.tdb` e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3; `FeSi-91Lac-LB.tdb` b0825ae47e3165133b7f6c7d1bf5c189071c91729f4b9dc42e76ad9d081d4561
- P-SI: `SiP-24Fav.tdb` b2cf26569758670dfb4949dfa6b4c4c49a95bdcfc5b54e23596bcf3a5eb4c551; `SiP-21Don.tdb` f90e7e27a7346c0a524c5d034e7b5886e1fe3c29aa716416ce313505e1003b43; `SiP-14Lia.tdb` dbac9d0fa327345990711a4b08ca6a901994e396d5354fb83a4d27e127fb2eae; `SiP-04Din-LB.tdb` 09f32a6a90905c36ac5ef60f1b17da959ddac742289f6af3c300808c1a7ff228

**Gd-Ge-Si**

- GD-GE: `GdGe-08Che.tdb` fc48e8e82696745edb2accb0d4c00d8c2ee9fa258e0b2a99316cf03fb94233ff
- GD-SI: `GdSi-07Hua.tdb` e9d1c9c91a440a0c4a1d36bebc6f7cc2b36ade4b4a7d445a31c22c966bc935b4
- GE-SI: `GeSi-92Ber-LB.tdb` f1f9fad361e69cdfebe6ad959e1395ceb31809284c4c971915ab874aa6045d2c; `GeSi-84Ole.tdb` 22f65f7d038399c1f96a0b49479374d3186f4245390bc76ef781417680e7fad6

**Co-Mn-Si**

- CO-MN: `CoMn-89Hua-LB.tdb` a3d3f4e459bb121288c6cfc08653ea4de88244f933ffa8753e147de299943718
- CO-SI: `CoSi-06Zha.tdb` 849716b03f938610d110fb62984db7ff0726ff00bd2e68a5a0e5c47433af5179; `CoSi-92Cho-LB.tdb` 9fb5aa520ab17aa5cab74dd30e406ecbd7d0ba3318df847e7d1ccdee473950c2
- MN-SI: `MnSi-18Lon.tdb` af43e353fc789e4831cbc517ee6f688b97e33928b3ec61f94f8b4aac391e0fae; `MnSi-15Zhe.tdb` 8a1bc52c308087599e4a2c22797c763b4f0192a92557c44494cfba4eb6655476; `MnSi-14Ber.tdb` 818a38de8ed219018c50f899f5593adf9c86c24e69492b05eeaf41981b8688a4; `MnSi-95Che.tdb` 77fa334a7463bc20e5f29e88f1f277e52fee48ee2af9b7ae1e1ebe4c439e43a6; `MnSi-91Tib-LB.tdb` 96ffc32b1928cce34f0e6217a4effa9c70cb4e3bae3b28eba4df73fb657a0d9b

**Fe-Mn-P**

- FE-MN: `FeMn-23Jac.tdb` b1d4b760eabbecaed228481258d9ed0e492ec87a500710a4da07f623450ad371; `FeMn-04Wit.tdb` df83d83606098227a3c4ec8e0ae81239ccda189f63af5f7ee1886a8a2b90d8c7; `FeMn-89Hua-LB.tdb` e2d34b9be367a6592d55ec938ccbdd03ee8ff5fe60c738aef370802237c719fb; `FeMn-89Hua-modified.tdb` 8767948ee291af1ef9b059b2c7afcc03d248c90512e1b6d2fb52f40903dd06e4; `FeMn-89Lee.tdb` 8d5883ffc9634f3577d0b3ded68da5f3f96c501faa7893d2fbba9bbe29c1d1bd; `FeMn-87Hua.tdb` 3c63e147d2ae5b365173e4eccd8453ec996a1703a13442fe2ac6eb4b563f7d23
- FE-P: `FeP-14Mie.tdb` dd88469e10d0e1594a2a01bea3edb5acebd0adbbed7b6d2462d015788d5ed152; `FeP-06Oht.tdb` eb48bb3f75bf74af270e5f4b038cec7813c1ca7bc05b524e9a6987be436ff3f8; `FeP-96Shi.tdb` 24a34412d29b7eb07f910edcca192f9f124a0136ef5003003e639be449b7ac2d; `FeP-90Gus-LB.tdb` fc41a6717da7517e23ad2b3550a4c5ad70745d1ac2862ef1d8bd26f98f5646ba
- MN-P: `MnP-14Mie.tdb` 26ad7901d51552be99382abff54d08bece32f1c45daf8e2881ab082059b4ad34; `MnP-07Tok.tdb` a557a0b4c71cfda4de4f03bd99cb8bb5cecc23038e6bf2207b1e48fa2eec2213; `MnP-01Mie.tdb` 10848464fabd372b159aec2be51469aac815cc9abdb7e443954efd4646612aea

**Al-Fe-Si**

- AL-FE: `AlFe-23Ila.tdb` 2210cc1e5240d7500fc61c5b76b62824d379c3651579f2e15d78d23ab5774f10; `AlFe-21Mur.tdb` 01ab7de1d7d061d43ce85c7eec2b69ddb2da2697be786914c2781796d42be107; `AlFe-19Ran.tdb` 7b14112fd3ae4d9c28eeaf82bd014bac2dc7d01240864e033355e170ba74fb9e; `AlFe-18Zie.tdb` 7be8d8a9158e1e624f9de2185cbfb13684569190b4c9b32b63b4fbd17a8f519a; `AlFe-17Zhe.tdb` ebe1dc119ebdbd61f4816770bd724ebb0f3589c9426dcf664ac2ae9791a38cfe; `AlFe-15Mie.tdb` b767413d93e5b7101bfdc52a40b8576a86911ec804d4556ec5d8320521396148; `AlFe-09Jac.tdb` 3a7e20dfdebcf7111cd54058c274a0f8eef5922bc23e245d7216daa4545b7f73; `AlFe-09Sun-no-option-F.tdb` 884d6fe9e57d8ed3070359cca0e94a13def64865778691cae1700b6b3e5ee075; `AlFe-09Sun.tdb` 5d81bdcb3a4d8f17612980486163cba99fe8f8b195d242369eaaab87c8f008dd; `AlFe-07Zha.tdb` 64a98b3da69234a790b1faf937696b4ffd70dbf885a4c9dda2af0fd121d35938; `AlFe-93Sei-LB.tdb` 565fb0ca7ceedee4e0be6840cbe46ab4aa3171ca5952293bbc3d8b7e69b2027f
- AL-SI: `AlSi-14Lia.tdb` 256542a28352f7562c47a15d334016301e88d508dc1cb7ba80d35b97dc3618a9; `AlSi-12Tan.tdb` 21db02512088b4f41983e308a9a1677ef9d19ef498bdf8e0dc7dc15319c1567e; `AlSi-97Feu-LB.tdb` c8b80517b049587863b37bde0719234e14e5e960e24c9f00e67f27fece0ea415; `AlSi-96Jac.tdb` 2f8447bac48ae55e9f24cb302ec4234d4d22e07b3e98026ef2ac4cee816ea94e; `AlSi-86Mey.tdb` ff4e72f4da77273dde6e9a2dc75f02d273b9bb011ec32e4929115eb1d56f21b3
- FE-SI: `FeSi-23Wit.tdb` 186057838279687890388d53d0898afaadcb01a9b56baec2b846f197b4ac37b6; `FeSi-17Cui.tdb` 93d3ce80d5ece2c2aaba3e0410cf53d17fb26458c97d884abc9a681326a5eb78; `FeSi-14Yua.tdb` b45ac7c1e94df43853b00f85aca124c47a7473ee1e3cfae89ca2cf76d1094d3b; `FeSi-12Ohn.tdb` e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3; `FeSi-91Lac-LB.tdb` b0825ae47e3165133b7f6c7d1bf5c189071c91729f4b9dc42e76ad9d081d4561

### TDB files tracked by git (informational: licence decision pending)

0 tracked: none

## 2. Stored Stage 5 (Gate 3, CALPHAD) reports (nothing recomputed)

| file | system | target composition | spec_sha256 | combinations | survivors | G1 | G2 | gate passed | file sha256 |
|---|---|---|---|---|---|---|---|---|---|
| ensemble_Al-Fe-Mn_Al16Fe5Mn5.json | AL-FE-MN | {"AL": 0.6154, "FE": 0.1923, "MN": 0.1923} | a414f295c1a6089c5f0816597697de048c481071e015d2c8c8fe1fac27644aac | 594 | 313 | True | True | True | b98f973ab404b88373486a51112c0919c3fe26c5b972c11c0bd3fac6f2ff5d1f |
| ensemble_B-Fe-Nd_Nd2Fe14B.json | B-FE-ND | {"B": 0.058806, "FE": 0.823582, "ND": 0.117612} | 316cc2dbc8609c3d5fc0b3cde5d66d7523a77486f8d070540f6f7bfcc73f8733 | 84 | 78 | True | True | True | b338d08881a9a829e4ae594a77f1f4ec4bc60ec8704b7bc92914cb3dded2dabf |
| ensemble_Fe-La-Si_La7.1Fe82.1Si10.8.json | FE-LA-SI | {"FE": 0.821, "LA": 0.071, "SI": 0.108} | f69a41acac841fd5ab798ea469f1d666266bc870f34aa2e045d207ee9e15e669 | 20 | 16 | True | True | True | 26889422d21b04e1f2228159dcc26481cd82620eb939fad8e16a0a07ba927550 |
| screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json | FE-LA-SI | {"FE": 0.821, "LA": 0.071, "SI": 0.108} | f69a41acac841fd5ab798ea469f1d666266bc870f34aa2e045d207ee9e15e669 | 20 | 16 | True | True | True | 96399c210b637749e6b272b550fa4fc6d91f02022e7ec4eab8f18ad9a4a227c8 |

## 3. Materials Project

Key present: yes (the value is never printed).
Client: mp_api.client.MPRester 0.46.4; database release: 2026.09.28; date: 2026-12-02.
Call: `get_entries_in_chemsys(elements, additional_criteria={"thermo_types": ["GGA_GGA+U"]})` once per distinct pair and once per system (46 calls).

Key check (the same call on Fe-La-Si): entry mp-662529 found: mp-662529-GGA

| system | ternary entries | min ternary E_hull (informative) eV/atom | ternary entries <= 0.025 | compounds per binary edge |
|---|---|---|---|---|
| Fe-La-Si | 7 | 0.0 | 4 | Fe-La: 1, Fe-Si: 13, La-Si: 10 |
| B-Fe-Nd | 9 | 0.0 | 6 | B-Fe: 14, B-Nd: 6, Fe-Nd: 6 |
| Mn-Ni-Sn | 6 | 0.01119 | 1 | Mn-Ni: 5, Mn-Sn: 12, Ni-Sn: 9 |
| Cr-Fe-Ni | 0 |  | 0 | Cr-Fe: 8, Cr-Ni: 13, Fe-Ni: 17 |
| Al-Fe-Mn | 4 | 0.0 | 2 | Al-Fe: 14, Al-Mn: 11, Fe-Mn: 6 |
| Mn-Ni-Si | 12 | 0.0 | 3 | Mn-Ni: 5, Mn-Si: 14, Ni-Si: 11 |
| Co-Ge-Mn | 7 | 0.0 | 5 | Co-Ge: 12, Co-Mn: 4, Ge-Mn: 14 |
| Ga-Mn-Ni | 12 | 0.0 | 8 | Ga-Mn: 14, Ga-Ni: 13, Mn-Ni: 5 |
| In-Mn-Ni | 1 | 0.03854 | 0 | In-Mn: 2, In-Ni: 13, Mn-Ni: 5 |
| Fe-P-Si | 3 | 0.0 | 1 | Fe-P: 9, Fe-Si: 13, P-Si: 5 |
| Gd-Ge-Si | 0 |  | 0 | Gd-Ge: 3, Gd-Si: 6, Ge-Si: 6 |
| Co-Mn-Si | 7 | 0.0 | 3 | Co-Mn: 4, Co-Si: 6, Mn-Si: 14 |
| Fe-Mn-P | 7 | 0.0 | 4 | Fe-Mn: 6, Fe-P: 9, Mn-P: 12 |
| Al-Fe-Si | 9 | 0.0 | 8 | Al-Fe: 14, Al-Si: 3, Fe-Si: 13 |

**Fe-La-Si: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1080643-GGA | LaFeSi2 | Cmcm | 0.0 | 8 | not returned |
| mp-4088-GGA | La(FeSi)2 | I4/mmm | 0.0 | 5 | not returned |
| mp-505332-GGA | LaFeSi | P4/nmm | 0.0 | 6 | not returned |
| mp-662529-GGA | LaFe9Si4 | I4/mcm | 0.0189 | 28 | not returned |

**B-Fe-Nd: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1106404-GGA | Nd(FeB)4 | P4_2/n | 0.0 | 18 | not returned |
| mp-8793-GGA | Nd5(FeB3)2 | R-3m | 0.0 | 13 | not returned |
| mp-650968-GGA | Nd5(FeB)18 | Pccn | 0.00094 | 164 | not returned |
| mp-5182-GGA | Nd2Fe14B | P4_2/mnm | 0.00112 | 68 | not returned |
| mp-568158-GGA | Nd2Fe23B3 | I-43d | 0.00853 | 112 | not returned |
| mp-641957-GGA | Nd(Fe2B)6 | R-3m | 0.02279 | 19 | not returned |

**Mn-Ni-Sn: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-20440-GGA | MnNi2Sn | Fm-3m | 0.01119 | 4 | not returned |

**Al-Fe-Mn: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1221672-GGA | MnAl12Fe | Amm2 | 0.0 | 14 | not returned |
| mp-31185-GGA | MnAlFe2 | Fm-3m | 0.0 | 4 | not returned |

**Mn-Ni-Si: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1221554-GGA | MnSi2Ni | P2_1 | 0.0 | 8 | not returned |
| mp-20949-GGA | MnSiNi | Pnma | 0.0 | 12 | not returned |
| mp-22290-GGA | Mn6Si7Ni16 | Fm-3m | 0.0 | 29 | not returned |

**Co-Ge-Mn: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-19850-GGA | MnCo2Ge | Fm-3m | 0.0 | 4 | not returned |
| mp-1222148-GGA | Mn4Co11Ge5 | R-3m | 0.00847 | 20 | not returned |
| mp-22289-GGA | Mn2CoGe | F-43m | 0.01223 | 4 | not returned |
| mp-21286-GGA | MnCoGe | Pnma | 0.01419 | 12 | not returned |
| mp-20565-GGA | MnCoGe | P6_3/mmc | 0.02486 | 6 | not returned |

**Ga-Mn-Ni: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-601285-GGA | MnGaNi2 | I4/mmm | 0.0 | 4 | not returned |
| mp-1222110-GGA | MnGa2Ni9 | P4/mmm | 0.00237 | 12 | not returned |
| mp-606675-GGA | MnGaNi2 | Pnnm | 0.00307 | 56 | not returned |
| mp-20228-GGA | MnGaNi2 | Fm-3m | 0.00588 | 4 | not returned |
| mp-604537-GGA | MnGaNi2 | C2/m | 0.00682 | 20 | not returned |
| mp-1210773-GGA | MnGaNi | P6_3/mmc | 0.01131 | 6 | not returned |
| mp-1188501-GGA | Mn3Ga4Ni9 | P4/mmm | 0.01285 | 16 | not returned |
| mp-1189147-GGA | Mn3Ga4Ni9 | Pm-3m | 0.01877 | 16 | not returned |

**Fe-P-Si: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-9198-GGA | Fe(SiP)4 | P1 | 0.0 | 9 | not returned |

**Co-Mn-Si: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-4492-GGA | MnCo2Si | Fm-3m | 0.0 | 4 | not returned |
| mp-19809-GGA | MnCoSi | Pnma | 0.0123 | 12 | not returned |
| mp-13082-GGA | Mn2CoSi | F-43m | 0.02406 | 4 | not returned |

**Fe-Mn-P: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1101988-GGA | MnFeP | Pnma | 0.0 | 12 | not returned |
| mp-1221737-GGA | MnFe3P2 | Pm | 0.00962 | 18 | not returned |
| mp-1221749-GGA | Mn3FeP4 | Pm | 0.01042 | 8 | not returned |
| mp-1221626-GGA | MnFeP2 | Pmc2_1 | 0.01266 | 8 | not returned |

**Al-Fe-Si: ternary entries with E_hull <= 0.025 eV/atom**

| mp-id | formula | space group | E_hull | atoms per cell | magnetic ordering |
|---|---|---|---|---|---|
| mp-1229054-GGA | Al53Fe17Si12 | P-1 | 0.0 | 82 | not returned |
| mp-29110-GGA | Al2(FeSi)3 | P-1 | 0.0 | 16 | not returned |
| mp-867878-GGA | AlFe2Si | Fm-3m | 0.0 | 4 | not returned |
| mp-1229249-GGA | Al79(Fe13Si9)2 | P-1 | 0.00018 | 123 | not returned |
| mp-1190708-GGA | Al3Fe2Si | Fd-3m | 0.00035 | 24 | not returned |
| mp-29066-GGA | Al3Fe2Si3 | P2_1/c | 0.00685 | 64 | not returned |
| mp-505229-GGA | Al3FeSi2 | Pbcn | 0.00757 | 24 | not returned |
| mp-29111-GGA | Al2Fe3Si4 | Cmcm | 0.01008 | 18 | not returned |

## 4. SISSO side (no prediction is run)

- dft_sisso_predictor imports: yes
- pymatgen version: 2026.5.4
- GibbsComputedStructureEntry imports: True
- prototype filter (prototype_match) imports: True
- stage-five hook (desktop_screening_hook) imports: True


## 5. Eligibility (mechanical; no ranking, no choice)

Rules, applied in this order, first failing rule named:
- (a) available lineages after audit, upper bound for G2 (>= 2 on every edge)
- (b) MP ternary entry with E_hull <= 0.025 eV/atom
- (c) MP entry (a compound) on each binary edge
- (d) dft_sisso_predictor imports

NOT DECIDED means a rule could not be evaluated (MP not queried, or its query failed); it is not a negative finding.

| system | (a) lineages after audit, upper bound for G2 | (b) ternary E_hull <= 0.025 | (c) binary edges in MP | (d) predictor imports | status | first failing / undecided rule | stored report |
|---|---|---|---|---|---|---|---|
| Fe-La-Si | pass: FE-LA: 2; FE-SI: 5; LA-SI: 2 | pass: 4 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  | report exists (ensemble_Fe-La-Si_La7.1Fe82.1Si10.8.json: gate passed; screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json: gate passed) |
| B-Fe-Nd | pass: B-FE: 7; B-ND: 4; FE-ND: 3 | pass: 6 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  | report exists (ensemble_B-Fe-Nd_Nd2Fe14B.json: gate passed) |
| Mn-Ni-Sn | pass: MN-NI: 4; MN-SN: 2; NI-SN: 10 | pass: 1 ternary entries <= 0.025 (min E_hull 0.01119) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  |  |
| Cr-Fe-Ni | pass: CR-FE: 6; CR-NI: 6; FE-NI: 10 | FAIL: 0 ternary entries <= 0.025 (min E_hull None) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | b |  |
| Al-Fe-Mn | pass: AL-FE: 10; AL-MN: 8; FE-MN: 5 | pass: 2 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  | report exists (ensemble_Al-Fe-Mn_Al16Fe5Mn5.json: gate passed) |
| Mn-Ni-Si | pass: MN-NI: 4; MN-SI: 5; NI-SI: 9 | pass: 3 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  |  |
| Co-Ge-Mn | FAIL: CO-MN: 1 lineage | pass: 5 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | a |  |
| Ga-Mn-Ni | FAIL: engine error: RuntimeError: Need 3 binary pairs for ['GA', 'MN', 'NI'], found 2 | pass: 8 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | a |  |
| In-Mn-Ni | FAIL: IN-MN: 1 lineage | FAIL: 0 ternary entries <= 0.025 (min E_hull 0.03854) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | a |  |
| Fe-P-Si | pass: FE-P: 4; FE-SI: 5; P-SI: 4 | pass: 1 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  |  |
| Gd-Ge-Si | FAIL: GD-GE: 1 lineage, GD-SI: 1 lineage | FAIL: 0 ternary entries <= 0.025 (min E_hull None) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | a |  |
| Co-Mn-Si | FAIL: CO-MN: 1 lineage | pass: 3 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | NOT ELIGIBLE | a |  |
| Fe-Mn-P | pass: FE-MN: 5; FE-P: 4; MN-P: 3 | pass: 4 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  |  |
| Al-Fe-Si | pass: AL-FE: 10; AL-SI: 5; FE-SI: 5 | pass: 8 ternary entries <= 0.025 (min E_hull 0.0) | pass: every edge has an MP compound | pass: imports | ELIGIBLE |  |  |
